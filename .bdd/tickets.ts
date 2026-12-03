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
 */

import { createHash } from 'node:crypto';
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
}

export interface Section {
  readonly path: string;
  readonly kind: Kind;
  /** The content: text for `file` and `delta`, the raw bytes for `file64`. */
  readonly content: string | Uint8Array;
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

function marker(kind: Kind, path: string, part: number, parts: number): string {
  return `<!-- bdd:${kind} ${path} part ${part}/${parts} -->`;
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

export function manifestOf(raw: string): Entry[] | null {
  const body = lf(raw);
  const at = body.indexOf(MANIFEST_MARKER);
  if (at === -1) return null;
  const match = /~{4,}json\n([\s\S]*?)\n~{4,}/.exec(body.slice(at));
  if (match === null) throw new Error('the issue has a manifest marker and no manifest');
  const value = JSON.parse(match[1]) as { entries?: Entry[] };
  if (!Array.isArray(value.entries)) throw new Error('the manifest lists no entries');
  return value.entries;
}

/**
 * Publish the sections on the issue: one marked comment per part, then the manifest at
 * the end of the body (replacing an earlier one), then read every section back and
 * compare. Returns the manifest's entries.
 */
export function publish(issue: QualifiedPr, sections: readonly Section[]): Entry[] {
  const paths = sections.map(section => `${section.kind} ${section.path}`);
  const twice = paths.find((path, index) => paths.indexOf(path) !== index);
  if (twice !== undefined) throw new Error(`${twice} is listed twice`);
  const entries: Entry[] = [];
  for (const section of sections) {
    const text = carried(section);
    const parts = split(text);
    parts.forEach((part, index) => {
      const head = marker(section.kind, section.path, index + 1, parts.length);
      const f = fence(part);
      const body = `${head}\n${f}\n${part}\n${f}`;
      retriedWrite(
        () => void upsertComment({ kind: 'issue', ref: issue }, head, body),
        () => comments(issue).filter(comment => comment.body === body).length === 1
      );
    });
    entries.push({ path: section.path, kind: section.kind, parts: parts.length, sha256: sha256(section.content) });
  }
  const body = retriedRead(() => viewIssue(issue).body);
  const manifest = JSON.stringify({ version: 1, entries }, null, 1);
  const next = `${briefOf(body)}\n\n${MANIFEST_MARKER}\n## bdd: what this ticket carries\n\n~~~~json\n${manifest}\n~~~~\n`;
  if (next.trim() !== body.trim()) {
    retriedWrite(
      () => void forge('workitem.edit-body', { ref: issue, body: next }),
      () => viewIssue(issue).body.trim() === next.trim()
    );
  }
  const back = read(issue);
  for (const section of sections) {
    const got = back.find(entry => entry.path === section.path && entry.kind === section.kind);
    if (got === undefined || sha256(got.content) !== sha256(section.content)) {
      throw new Error(`${section.kind} ${section.path} does not read back as published`);
    }
  }
  return entries;
}

/** The issue's comments, as the forge lists them. */
function comments(issue: QualifiedPr) {
  return forge('workitem.comments', { subject: { kind: 'issue', ref: issue } }).comments;
}

/** Every section the issue's manifest lists, read from its comments and checked against the manifest. */
export function read(issue: QualifiedPr): Section[] {
  const entries = manifestOf(retriedRead(() => viewIssue(issue).body));
  if (entries === null) return [];
  const all = retriedRead(() => comments(issue));
  return entries.map(entry => {
    const parts: string[] = [];
    for (let part = 1; part <= entry.parts; part += 1) {
      const head = marker(entry.kind, entry.path, part, entry.parts);
      const found = all.filter(comment => comment.body.split('\n', 1)[0] === head);
      if (found.length !== 1) throw new Error(`${head}: ${found.length} comments carry it, not one`);
      const lines = found[0].body.split('\n');
      const f = lines[1];
      if (!/^~{4,}$/.test(f) || lines[lines.length - 1] !== f) throw new Error(`${head}: the comment is not one fenced section`);
      parts.push(lines.slice(2, -1).join('\n'));
    }
    const text = parts.join('');
    const content = entry.kind === 'file64' ? new Uint8Array(Buffer.from(text, 'base64')) : text;
    if (sha256(content) !== entry.sha256) throw new Error(`${entry.kind} ${entry.path}: the sha256 does not match the manifest`);
    return { path: entry.path, kind: entry.kind, content };
  });
}
