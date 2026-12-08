/**
 * The bdd package's tickets (the pack's .shared/docs/README.md, "Tickets"): an issue carries files as
 * marked sections, one comment per part, and lists them in a manifest at the end of its
 * body. Only scripts write tickets; agents never do.
 *
 * A section comment's first line is its marker, `<!-- bdd:<kind> <path> part <i>/<n> -->`,
 * then the text in a fence of tildes longer than any run of tildes inside it. `file` holds
 * a text file as it stands, `file64` a binary file in base64, `delta` the entries to add or
 * change in a file. The manifest lists every section the ticket carries now, with its part
 * count and the sha256 of its content (the decoded bytes for `file64`), so a reader takes
 * exactly the parts of this publication and refuses a ticket that does not match.
 *
 * A product ticket is also where a run saves its work as it goes (the pack's
 * .shared/docs/README.md, "Saving as it goes"): a cumulative publish adds or replaces only
 * the sections it is given, keeps the others, and writes no comment whose content the
 * manifest already holds. The manifest then says `complete: false` and lists the stages
 * saved so far in `progress`, until the run publishes in full (`complete: true`). A manifest
 * written before these fields existed is complete.
 */

import { createHash } from 'node:crypto';
import { lstatSync } from 'node:fs';
import { isAbsolute, normalize, sep } from 'node:path';
import { forge, input, item } from 'archon:script';
import type { QualifiedPr } from '../.shared/identity.ts';
import { viewIssue } from '../.shared/issue.ts';
import { upsertComment } from '../.shared/pr.ts';
import { workflowRepo } from '../.shared/remote.ts';
import { retriedRead, retriedWrite } from './retry.ts';

export const MANIFEST_MARKER = '<!-- bdd:manifest -->';
/** Below GitHub's 65,536 characters a comment holds, with room for the marker and fence. */
const PART_CHARS = 60000;

export type Kind = 'file' | 'file64' | 'delta';

export interface Entry {
  readonly path: string;
  readonly kind: Kind;
  readonly parts: number;
  readonly sha256: string;
  /**
   * A cumulative publish writes a changed file into the slot the manifest does not name, then
   * switches the manifest: a publish stopped half way leaves the published version whole.
   * Absent on sections written before slots existed (and by a non-cumulative publish).
   */
  readonly slot?: 'a' | 'b';
}

/** The manifest at the end of a ticket's body. */
export interface Manifest {
  readonly entries: readonly Entry[];
  /** True once a run published the ticket in full; false while a run is still saving into it. */
  readonly complete: boolean;
  /** The stages saved so far, such as `learn`, `features`, `architecture`, `feature:<id>`. */
  readonly progress: readonly string[];
}

export interface PublishOptions {
  /** Keep the manifest's other sections, and write no comment whose content it already holds. */
  readonly cumulative?: boolean;
  /** Default true. */
  readonly complete?: boolean;
  /** Default: the manifest's progress when cumulative, else none. */
  readonly progress?: readonly string[];
  /** Cumulative: paths to take out of the manifest (files the run deleted). */
  readonly remove?: readonly string[];
  /** Cumulative: paths whose saved-as-it-went entries (those with a slot) leave the manifest,
   * while an entry filed whole at the same path (a sprint ticket's delta) stays: a reset. */
  readonly removeSaved?: readonly string[];
}

export interface Section {
  readonly path: string;
  readonly kind: Kind;
  /** The content: text for `file` and `delta`, the raw bytes for `file64`. */
  readonly content: string | Uint8Array;
}

/**
 * The two kinds of sprint (the pack's .shared/docs/README.md, "Two kinds of sprint"): the
 * `foundation`, a product's first, carries no feature (bdd-foundation-ship builds it); a `coding`
 * sprint carries one to three features (bdd-sprint-ship builds it).
 */
export type SprintKind = 'foundation' | 'coding';

export interface SprintMarker {
  readonly product: number;
  readonly kind: SprintKind;
  /** The sprint's features in order; empty for the foundation. */
  readonly features: readonly string[];
}

const FEATURE_ID = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const FOUNDATION_WORD = '@foundation';

/**
 * The marker a sprint ticket's body begins with: `<!-- bdd:sprint <product> @foundation -->`
 * for the foundation, `<!-- bdd:sprint <product> <feature>+<feature> -->` for a coding sprint.
 * The one writer of the marker (bdd-split) and its readers go through this file.
 */
export function sprintMarkerText(marker: SprintMarker): string {
  if (!Number.isInteger(marker.product) || marker.product <= 0) throw new Error(`a sprint marker names a product number, not ${marker.product}`);
  if (marker.kind === 'foundation') {
    if (marker.features.length !== 0) throw new Error('the foundation sprint carries no feature');
    return `<!-- bdd:sprint ${marker.product} ${FOUNDATION_WORD} -->`;
  }
  if (marker.kind !== 'coding') throw new Error(`unknown sprint kind ${String(marker.kind)}`);
  checkFeatures(marker.features);
  return `<!-- bdd:sprint ${marker.product} ${marker.features.join('+')} -->`;
}

function checkFeatures(features: readonly string[]): void {
  if (features.length === 0 || features.length > 3) throw new Error(`a coding sprint carries one to three features, not ${features.length}`);
  for (const feature of features) {
    if (!FEATURE_ID.test(feature)) throw new Error(`the sprint names ${JSON.stringify(feature)}, which is no feature id`);
  }
  const twice = features.find((feature, index) => features.indexOf(feature) !== index);
  if (twice !== undefined) throw new Error(`the sprint names ${twice} twice`);
}

/**
 * The sprint a ticket body's first line names, or null when the body does not begin with a
 * sprint marker (the issue is no sprint). A marker of the foundation reads as kind
 * `foundation` with no feature; a marker naming features reads as `coding`, also on a ticket
 * filed before the two kinds existed (its first sprint carried the foundation and a feature).
 * A marker that begins as a sprint's and says anything else is refused.
 */
export function sprintMarker(body: string): SprintMarker | null {
  const first = lf(body).split('\n', 1)[0];
  if (!first.startsWith('<!-- bdd:sprint ')) return null;
  // The line exactly as the writer wrote it, as the forge's recovery by marker compares it.
  const match = /^<!-- bdd:sprint ([1-9]\d*) (\S+) -->$/.exec(first);
  if (match === null) throw new Error(`the sprint marker ${JSON.stringify(first)} names no product and sprint`);
  const product = Number(match[1]);
  if (match[2] === FOUNDATION_WORD) return { product, kind: 'foundation', features: [] };
  const features = match[2].split('+');
  checkFeatures(features);
  return { product, kind: 'coding', features };
}

/** The issue this run is on: its item `issue-<n>`, or the `number` input when it is on no item. */
export function thisIssue(): QualifiedPr {
  const repo = workflowRepo();
  const key = item()?.item.key ?? '';
  const fromKey = /^issue-(\d+)$/.exec(key)?.[1];
  const bound = input('number').trim();
  const number = Number(fromKey ?? bound);
  if (!Number.isInteger(number) || number <= 0) {
    throw new Error(`the run is on item "${key}" and has no number input: it names no issue`);
  }
  if (fromKey !== undefined && bound !== '' && Number(bound) !== number) {
    throw new Error(`the number input ${bound} is not the run's item ${key}`);
  }
  return { repo, number };
}

export function sha256(content: string | Uint8Array): string {
  return createHash('sha256').update(content).digest('hex');
}

function fence(text: string): string {
  const longest = Math.max(3, ...[...text.matchAll(/~+/g)].map(run => run[0].length));
  return '~'.repeat(longest + 1);
}

function marker(kind: Kind, path: string, part: number, parts: number, slot?: 'a' | 'b'): string {
  return `<!-- bdd:${kind} ${path} part ${part}/${parts}${slot === undefined ? '' : ` slot ${slot}`} -->`;
}

/** The text a section carries in its comments: base64 for a binary file. */
function carried(section: Section): string {
  if (section.kind === 'file64') return Buffer.from(section.content as Uint8Array).toString('base64');
  if (typeof section.content !== 'string') throw new Error(`${section.path}: a ${section.kind} section holds text`);
  return section.content;
}

/** Split text into parts of at most PART_CHARS characters, cutting at line ends where it can. */
function split(text: string): string[] {
  const parts: string[] = [];
  let rest = text;
  while (rest.length > PART_CHARS) {
    let cut = rest.lastIndexOf('\n', PART_CHARS);
    if (cut <= 0) {
      cut = PART_CHARS;
      // Never between the two halves of one character (a surrogate pair).
      const code = rest.charCodeAt(cut - 1);
      if (code >= 0xd800 && code <= 0xdbff) cut -= 1;
    } else cut += 1;
    parts.push(rest.slice(0, cut));
    rest = rest.slice(cut);
  }
  parts.push(rest);
  return parts;
}

/** A body as a person saving it in the forge's web editor leaves it: with CRLF line ends. */
function lf(body: string): string {
  return body.replace(/\r\n/g, '\n');
}

/** The brief: the issue body before the manifest, trimmed. */
export function briefOf(raw: string): string {
  const body = lf(raw);
  const at = body.indexOf(MANIFEST_MARKER);
  return (at === -1 ? body : body.slice(0, at)).trim();
}

/** The ticket's manifest, or null when the body has none. */
export function manifestFull(raw: string): Manifest | null {
  const body = lf(raw);
  const at = body.indexOf(MANIFEST_MARKER);
  if (at === -1) return null;
  const match = /~{4,}json\n([\s\S]*?)\n~{4,}/.exec(body.slice(at));
  if (match === null) throw new Error('the issue has a manifest marker and no manifest');
  const value = JSON.parse(match[1]) as { entries?: Entry[]; complete?: unknown; progress?: unknown };
  if (!Array.isArray(value.entries)) throw new Error('the manifest lists no entries');
  const progress = Array.isArray(value.progress) ? value.progress.filter((p): p is string => typeof p === 'string') : [];
  return { entries: value.entries, complete: value.complete !== false, progress };
}

export function manifestOf(raw: string): Entry[] | null {
  return manifestFull(raw)?.entries.slice() ?? null;
}

/**
 * Publish the sections on the issue: one marked comment per part, then the manifest at
 * the end of the body (replacing an earlier one), then read every section back and
 * compare. Cumulative: the manifest's other sections stay, and a section whose content
 * the manifest already holds is not written again. Returns the manifest's entries.
 */
export function publish(issue: QualifiedPr, sections: readonly Section[], options: PublishOptions = {}): Entry[] {
  const paths = sections.map(section => `${section.kind} ${section.path}`);
  const twice = paths.find((path, index) => paths.indexOf(path) !== index);
  if (twice !== undefined) throw new Error(`${twice} is listed twice`);
  const before = options.cumulative ? manifestFull(retriedRead(() => viewIssue(issue).body)) : null;
  const held = new Map((before?.entries ?? []).map(entry => [`${entry.kind} ${entry.path}`, entry]));
  const entries: Entry[] = [];
  const written: Entry[] = [];
  for (const section of sections) {
    const same = held.get(`${section.kind} ${section.path}`);
    if (same !== undefined && same.sha256 === sha256(section.content)) {
      entries.push(same);
      continue;
    }
    // Cumulative: the slot the manifest does not name, so the published version stays whole
    // until the manifest switches to this one.
    const slot = options.cumulative ? (same?.slot === 'a' ? 'b' : 'a') : undefined;
    const text = carried(section);
    const parts = split(text);
    parts.forEach((part, index) => {
      const head = marker(section.kind, section.path, index + 1, parts.length, slot);
      const f = fence(part);
      const body = `${head}\n${f}\n${part}\n${f}`;
      retriedWrite(
        () => void upsertComment({ kind: 'issue', ref: issue }, head, body),
        () => comments(issue).some(comment => comment.body === body)
      );
    });
    const entry: Entry = { path: section.path, kind: section.kind, parts: parts.length, sha256: sha256(section.content), ...(slot ? { slot } : {}) };
    entries.push(entry);
    written.push(entry);
  }
  const given = new Set(entries.map(entry => `${entry.kind} ${entry.path}`));
  const removed = new Set(options.remove ?? []);
  const removedSaved = new Set(options.removeSaved ?? []);
  const all = [
    ...(before?.entries ?? []).filter(
      entry =>
        !given.has(`${entry.kind} ${entry.path}`) &&
        !removed.has(entry.path) &&
        !(removedSaved.has(entry.path) && entry.slot !== undefined)
    ),
    ...entries,
  ];
  const body = retriedRead(() => viewIssue(issue).body);
  const manifest = JSON.stringify(
    {
      version: 1,
      complete: options.complete ?? true,
      progress: options.progress ?? before?.progress ?? [],
      entries: all,
    },
    null,
    1
  );
  const next = `${briefOf(body)}\n\n${MANIFEST_MARKER}\n## bdd: what this ticket carries\n\n~~~~json\n${manifest}\n~~~~\n`;
  if (next.trim() !== body.trim()) {
    retriedWrite(
      () => void forge('workitem.edit-body', { ref: issue, body: next }),
      () => viewIssue(issue).body.trim() === next.trim()
    );
  }
  // What this publish wrote reads back as written; the sections it kept were checked when written.
  if (written.length > 0) {
    const back = readEntries(issue, written);
    for (const entry of written) {
      const got = back.find(section => section.path === entry.path && section.kind === entry.kind);
      if (got === undefined || sha256(got.content) !== entry.sha256) {
        throw new Error(`${entry.kind} ${entry.path} does not read back as published`);
      }
    }
  }
  return all;
}

/** The issue's comments, as the forge lists them. */
function comments(issue: QualifiedPr) {
  return forge('workitem.comments', { subject: { kind: 'issue', ref: issue } }).comments;
}

/**
 * A path a ticket may name: relative, its parts as written plain names (no empty part, no `.` or
 * `..`), inside the checkout, never under .git/ or .archon/ in any letter case (the checkout's
 * file system may not tell cases apart). The path comes from issue comments, so it is checked
 * before anything is written there.
 */
export function safePath(path: string): string {
  if (typeof path !== 'string' || path === '' || path.includes('\0') || path.includes('\\')) {
    throw new Error(`the ticket names an empty or malformed path ${JSON.stringify(path)}`);
  }
  const parts = path.split('/');
  if (isAbsolute(path) || parts.some(part => part === '' || part === '.' || part === '..')) {
    throw new Error(`the ticket names ${path}, which is not a plain path inside the checkout`);
  }
  const top = parts[0].toLowerCase();
  if (top === '.git' || top === '.archon') {
    throw new Error(`the ticket names ${path}, which is outside the checkout's own files`);
  }
  return normalize(path);
}

/**
 * `safePath`, and nothing on the way to it in the checkout (cwd) is a link or not a folder: a
 * link could lead the write outside the checkout. A path not there yet is fine; any other error
 * reading it is not.
 */
export function checkoutPath(path: string): string {
  const p = safePath(path);
  const parts = p.split(sep);
  for (let i = 1; i <= parts.length; i += 1) {
    const at = parts.slice(0, i).join(sep);
    let st;
    try {
      st = lstatSync(at);
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ENOENT') break; // not there yet: nothing below it either
      throw new Error(`the ticket names ${path}, and ${at} cannot be read: ${(error as Error).message}`);
    }
    if (st.isSymbolicLink()) throw new Error(`the ticket names ${path}, and ${at} in the checkout is a link`);
    if (i < parts.length && !st.isDirectory()) throw new Error(`the ticket names ${path}, and ${at} is not a folder`);
  }
  return p;
}

/** Every section the issue's manifest lists, read from its comments and checked against the
 * manifest. A manifest naming an unsafe path is refused whole. */
export function read(issue: QualifiedPr): Section[] {
  const entries = manifestOf(retriedRead(() => viewIssue(issue).body));
  if (entries === null) return [];
  for (const entry of entries) safePath(entry.path);
  return readEntries(issue, entries);
}

/** The given manifest entries, read from the issue's comments and checked against their sha256. */
function readEntries(issue: QualifiedPr, entries: readonly Entry[]): Section[] {
  const all = retriedRead(() => comments(issue));
  return entries.map(entry => {
    // Every comment carrying each part. Two writers racing on one marker can leave two: the
    // manifest's sha256 tells which make up this publication.
    const choices: string[][] = [];
    for (let part = 1; part <= entry.parts; part += 1) {
      const head = marker(entry.kind, entry.path, part, entry.parts, entry.slot);
      const found = all.filter(comment => comment.body.split('\n', 1)[0] === head);
      if (found.length === 0) throw new Error(`${head}: no comment carries it`);
      choices.push(
        found.map(comment => {
          const lines = comment.body.split('\n');
          const f = lines[1];
          if (!/^~{4,}$/.test(f) || lines[lines.length - 1] !== f) throw new Error(`${head}: the comment is not one fenced section`);
          return lines.slice(2, -1).join('\n');
        })
      );
    }
    const decode = (text: string) => (entry.kind === 'file64' ? new Uint8Array(Buffer.from(text, 'base64')) : text);
    let combos: string[][] = [[]];
    for (const options of choices) {
      combos = combos.flatMap(head => options.map(option => [...head, option]));
      if (combos.length > 64) throw new Error(`${entry.kind} ${entry.path}: too many comments carry its parts`);
    }
    for (const combo of combos) {
      const content = decode(combo.join(''));
      if (sha256(content) === entry.sha256) return { path: entry.path, kind: entry.kind, content };
    }
    throw new Error(`${entry.kind} ${entry.path}: the sha256 does not match the manifest`);
  });
}
