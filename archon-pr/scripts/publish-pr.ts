/**
 * Push the branch, then publish the pull request and record its verified identity.
 *
 * Everything this node needs is what its caller holds, so no model step precedes it (bdd v4,
 * stage 3a: a model asked which pull request the round continues gave three answers in three
 * rounds). It owns publication, including the push and PR writes, and proves each landed,
 * through the forge plugin. When its caller allows it and the run wrote a non-empty
 * `pr-description.md`, it also writes that as the description's marked section, keeping every
 * other byte of the description. The push comes first and refuses on any failure
 * (./.shared/push.ts), so a pull request is never created for a head the remote does not have.
 *
 * A named pull request is continued: the push goes to its own head as the forge reports it, and
 * only while it is open. With none named, an open pull request for the branch IS the pull
 * request, and a second one is never opened for it; only when there is none is one opened, from
 * the caller's title and body file. The push is by merge only: it never forces.
 *
 * Bound inputs (`with:` bindings, canonical text in env):
 * - INPUTS_REPO: `<host>/<owner>/<name>` (or `{host, path}`): the repository, base and head;
 *   empty reads it from the checkout's `origin`.
 * - INPUTS_PULL_REQUEST: the pull request to continue, or empty or `null`.
 * - INPUTS_BRANCH: the branch to push and open from; empty is the checkout's branch.
 * - INPUTS_BASE: the base of a new pull request; empty is $BASE_BRANCH.
 * - INPUTS_TITLE / INPUTS_BODY: the title and the body file in $ARTIFACTS_DIR, for a new one.
 * - INPUTS_DRAFT: `true` opens a draft.
 * - INPUTS_PUBLISH_DESCRIPTION: `true` writes a non-empty `pr-description.md` as the section.
 */

import { readFileSync, unlinkSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { encodePrPublicationRecord, PR_CREATE_RECORD, DESCRIPTION_SECTION, createPr, editPrBody, findOpenPrByHead, viewPr } from '../../.shared/pr.ts';
import { artifactsDir, emit, ForgeError, input, refuse } from 'archon:script';
import { type PrRecord, type QualifiedPr } from '../../.shared/identity.ts';
import { nullableJson } from '../../.shared/inputs.ts';
import { gitOrThrow } from '../../.shared/git.ts';
import { pushHead } from '../../.shared/push.ts';

type Repo = QualifiedPr['repo'];

const { start: SECTION_START, end: SECTION_END } = DESCRIPTION_SECTION;

async function descriptionMarkers(markdown: string): Promise<{ marker: string; at: number }[]> {
  const candidates: { marker: string; at: number; token: string }[] = [];
  const tagged = markdown.replace(
    new RegExp(Object.values(DESCRIPTION_SECTION).join('|'), 'g'),
    (marker: string, at: number) => {
      const token = ` archon-description-position-${at} `;
      candidates.push({ marker, at, token });
      // Legacy sections put the closing delimiter directly after a Markdown table.
      // Separate it for recognition only; raw HTML containers still own their comments.
      const separator = marker === SECTION_END && (at === 0 || markdown[at - 1] === '\n') ? '\n\n' : '';
      return `${separator}<!--${token}-->`;
    }
  );
  const comments = new Set<string>();
  const nested = new Set<string>();
  await new HTMLRewriter()
    .on('*', { comments: comment => { nested.add(comment.text); } })
    .onDocument({ comments: comment => { comments.add(comment.text); } })
    .transform(new Response(Bun.markdown.html(tagged)))
    .text();
  return candidates.filter(candidate => comments.has(candidate.token) && !nested.has(candidate.token));
}

function blockSeparator(value: string): string {
  return value === '' || value.endsWith('\n\n') ? '' : value.endsWith('\n') ? '\n' : '\n\n';
}

/**
 * The description with `section` between the delivery markers: replacing what lies
 * between an existing pair, or appended as a new pair. Text outside the markers is
 * never changed, and a marker that does not pair is refused rather than guessed at.
 */
async function withDescriptionSection(live: string, section: string): Promise<string> {
  const block = `${SECTION_START}\n${section}${blockSeparator(section)}${SECTION_END}`;
  const markers = await descriptionMarkers(live);
  let composed: string;
  let blockAt: number;
  const starts = markers.filter(entry => entry.marker === SECTION_START).map(entry => entry.at);
  const ends = markers.filter(entry => entry.marker === SECTION_END).map(entry => entry.at);
  if (starts.length === 0 && ends.length === 0) {
    const separator = blockSeparator(live);
    blockAt = live.length + separator.length;
    composed = `${live}${separator}${block}\n`;
  } else {
    const [start] = starts;
    const [end] = ends;
    if (starts.length !== 1 || ends.length !== 1 || start === undefined || end === undefined || end < start) {
      throw new Error(
        'the description has an unpaired or repeated archon-delivery-description marker; fix it by hand'
      );
    }
    blockAt = start;
    composed = live.slice(0, start) + block + live.slice(end + SECTION_END.length);
  }
  const pair = await descriptionMarkers(composed);
  if (
    pair.length !== 2 ||
    pair[0]?.marker !== SECTION_START || pair[0].at !== blockAt ||
    pair[1]?.marker !== SECTION_END || pair[1].at !== blockAt + block.length - SECTION_END.length
  ) {
    throw new Error('the composed description hides or adds delivery markers; close Markdown fences and HTML containers before publishing');
  }
  return composed;
}

/** Whether the description section is written: the caller allows it and the run wrote one. */
function describe(artifacts: string): boolean {
  if (input('publish_description').trim() !== 'true') return false;
  try {
    return readFileSync(join(artifacts, 'pr-description.md'), 'utf8').trim() !== '';
  } catch {
    return false;
  }
}

/**
 * The prepared section's content, with any reserved delivery marker it would render as
 * structure escaped into visible text.
 *
 * An agent describing these mechanics quotes a marker in prose; written raw it would
 * become a structural delimiter. Escaping its `<` keeps exactly what a reader sees
 * (`<!-- archon-delivery-description -->` as text) and removes the structure, so the
 * common case publishes instead of refusing. Markers in Markdown code are already text
 * and are left as they are.
 */
async function preparedSection(artifacts: string): Promise<string> {
  const section = readFileSync(join(artifacts, 'pr-description.md'), 'utf8');
    const markers = await descriptionMarkers(section);
  if (markers.length === 0) return section;
  let escaped = section;
  for (const { at } of [...markers].sort((a, b) => b.at - a.at)) {
    escaped = `${escaped.slice(0, at)}&lt;${escaped.slice(at + 1)}`;
  }
  if ((await descriptionMarkers(escaped)).length > 0) {
    throw new Error('pr-description.md contains reserved description markers; put literal examples in Markdown code');
  }
  console.error(
    `publish-pr: escaped ${String(markers.length)} reserved description marker(s) that pr-description.md wrote outside Markdown code.`
  );
  return escaped;
}

async function applyDescription(pr: PrRecord, section: string): Promise<void> {
  const ref = { repo: pr.repo, number: pr.number };
  const live = viewPr(ref).body;
  const body = await withDescriptionSection(live, section);
  if (body === live) {
    console.error(`publish-pr: ${pr.url}'s description section is already current.`);
    return;
  }
  editPrBody(ref, body);
}

function recordPublishedPr(claimPath: string, pr: PrRecord, required: boolean): void {
  if (!required) return;
  try {
    writeFileSync(claimPath, encodePrPublicationRecord({ pr }), { mode: 0o600 });
  } catch (error) {
    throw new Error(
      `published and verified ${pr.url}, but could not record its identity at ${claimPath}; continue this PR explicitly: ${error instanceof Error ? error.message : String(error)}`,
      { cause: error }
    );
  }
}

function repoOf(value: string): Repo {
  let text = value.trim();
  if (text === '') {
    // No repository named: the checkout's origin, in its canonical form.
    // The configured URL, not `remote get-url`, which applies url.*.insteadOf rewrites.
    text = gitOrThrow('config', '--get', 'remote.origin.url')
      .replace(/^git@([^:]+):/, '$1/')
      .replace(/^(ssh|https?):\/\/(git@)?/, '')
      .replace(/\.git$/, '');
  }
  if (text.startsWith('{')) return JSON.parse(text) as Repo;
  const at = text.indexOf('/');
  if (at <= 0 || !text.slice(at + 1).includes('/')) throw new Error(`the repository ${JSON.stringify(text)} is not <host>/<owner>/<name>`);
  return { host: text.slice(0, at), path: text.slice(at + 1).replace(/\.git$/, '') };
}

function publish(hasDescription: boolean): PrRecord {
  const repo = repoOf(input('repo'));
  const headRepo = repo;
  const artifacts = artifactsDir();
  const named = nullableJson(input('pull_request')) as number | null;

  if (named !== null) {
    const view = viewPr({ repo, number: named });
    const prHeadRepo = view.pr.head_repo;
    if (view.pr.state !== 'open') {
      throw new Error(`pull request ${String(named)} is ${view.pr.state}; nothing is pushed`);
    }
    if (prHeadRepo === null) {
      throw new Error(`pull request ${String(named)}'s head repository is gone; nothing is pushed`);
    }
    pushHead({ repo, head_repo: prHeadRepo, head: view.pr.head });
    // The run continues a named pull request: its draft state belongs to its author,
    // and its description changes only by the section publish() applies when allowed.
    recordPublishedPr(join(artifacts, PR_CREATE_RECORD), view.pr, hasDescription);
    return view.pr;
  }

  const head = input('branch').trim() || gitOrThrow('branch', '--show-current');
  if (!head) throw new Error('the checkout is on no branch and the caller named none');
  const headRevision = pushHead({ repo, head_repo: headRepo, head });

  const open = findOpenPrByHead(repo, headRepo, head);
  if (open) {
    console.error(`publish-pr: ${open.pr.url} already has this head, so no pull request was opened.`);
    recordPublishedPr(join(artifacts, PR_CREATE_RECORD), open.pr, hasDescription);
    return open.pr;
  }

  const bodyFile = input('body').trim();
  const title = input('title').trim();
  if (!bodyFile || !title) {
    throw new Error(`no open pull request has ${headRepo.path}:${head}, and the caller gave no title and body to open one with`);
  }
  if (bodyFile.includes('/') || bodyFile.startsWith('.')) throw new Error(`the body file ${JSON.stringify(bodyFile)} must be a file name in $ARTIFACTS_DIR`);
  const bodyPath = join(artifacts, bodyFile);
  // A local read failure sent no create; it must not leave a claim blocking retry.
  readFileSync(bodyPath, 'utf8');

  // Killing the script cannot cancel a submitted forge write. Keep this claim even
  // after success: a retry may only reconcile it.
  const claimPath = join(artifacts, PR_CREATE_RECORD);
  try {
    writeFileSync(claimPath, encodePrPublicationRecord({ repo, headRepo, head }), { flag: 'wx', mode: 0o600 });
  } catch (error) {
    if (error instanceof Error && 'code' in error && error.code === 'EEXIST') {
      throw new Error(
        `a previous PR create is unresolved; no open PR was found for ${headRepo.path}:${head}. Reconcile the write recorded at ${claimPath} before creating another PR`
      );
    }
    throw error;
  }
  try {
    const pr = createPr(
      {
        repo,
        headRepo,
        head,
        headRevision,
        base: input('base').trim() || process.env.BASE_BRANCH || 'main',
        title,
        bodyPath,
        draft: input('draft').trim() === 'true',
      }
    );
    recordPublishedPr(claimPath, pr, true);
    return pr;
  } catch (error) {
    // A forge refusal is definite: no write was sent, so the claim would only block
    // a retry. Every other failure may have left a pull request behind.
    if (error instanceof ForgeError && error.mutation?.outcome === 'refused') {
      unlinkSync(claimPath);
    }
    throw error;
  }
}

// Check the caller's wiring before pushing; check the prepared text only once the push and
// the pull request are in place, so a description the run cannot write costs the
// description and never the round's commits.
async function publishWithDescription(): Promise<PrRecord> {
  const declared = describe(artifactsDir());
  const pr = publish(declared);
  if (!declared) return pr;
  try {
    // The edit does not move the head, so the head-verified record stays the output.
    await applyDescription(pr, await preparedSection(artifactsDir()));
  } catch (error) {
    throw new Error(
      `pushed and published ${pr.url}, but did not write its description section: ${error instanceof Error ? error.message : String(error)}`,
      { cause: error }
    );
  }
  return pr;
}

try {
  emit(await publishWithDescription());
} catch (error) {
  refuse(`publish-pr: ${error instanceof Error ? error.message : String(error)}`);
}
