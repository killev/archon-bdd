/**
 * The one comment on a product ticket about answers a sprint handed upward (rc.23, E46): written by
 * the sprint's publish when an entry is handed, by bdd-split when it stops on one, and by
 * bdd-requirements' publish once the feature list took the entries in. One marker, so a person
 * reads one comment, as things stand now.
 */

export const UPWARD_MARKER = '<!-- bdd:upward -->';

export interface UpwardEntry {
  readonly sprint: number;
  readonly feature: string;
  readonly what: string;
  readonly quote?: string;
}

function cell(text: string): string {
  return text.replace(/\|/g, '\\|').replace(/\s*\n\s*/g, ' ');
}

/** The entries as a table: sprint, feature, what changes, and the owner's words. */
export function upwardTable(entries: readonly UpwardEntry[]): string {
  const rows = entries.map(e => `| #${e.sprint} | \`${e.feature}\` | ${cell(e.what)} | ${cell(e.quote ?? '')} |`);
  return "| Sprint | Feature | What changes | The owner's words |\n|---|---|---|---|\n" + rows.join('\n');
}

export function upwardComment(heading: string, text: string, entries: readonly UpwardEntry[]): string {
  return [UPWARD_MARKER, heading, text, ...(entries.length ? [upwardTable(entries)] : [])].join('\n\n');
}
