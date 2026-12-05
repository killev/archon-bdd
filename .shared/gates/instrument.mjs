// For <pack>/.shared/gates/mutate.py: puts the logic mutants of the Stryker instrumenter into the
// files and lines asked, in place: conditions, booleans, and/or, equality, nothing else. Each
// mutant stays off until the app is told its id (switch.cjs on the server, a script at the top
// of the page in the browser). TypeScript files also get `// @ts-nocheck` and every file
// `/* eslint-disable */`, so a build that checks types or lints still builds them.
// Usage: node instrument.mjs <folder the instrumenter is installed in> <spec.json> <out.json>
//   spec: [{"file": "<path>", "ranges": [[<first line>, <last line>], ...]}]   (lines from 1)
//   out:  [{"id", "file", "line", "mutator", "replacement", "original"}]       (lines from 1)
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [home, specPath, outPath] = process.argv.slice(2);
const entry = path.join(home, 'node_modules', '@stryker-mutator', 'instrumenter', 'dist', 'src', 'index.js');
const { Instrumenter, disableTypeChecks } = await import(pathToFileURL(entry).href);

const KEEP = ['ConditionalExpression', 'BooleanLiteral', 'LogicalOperator', 'EqualityOperator'];
const ALL = ['ArithmeticOperator', 'ArrayDeclaration', 'ArrowFunction', 'AssignmentOperator', 'BlockStatement',
  'BooleanLiteral', 'ConditionalExpression', 'EqualityOperator', 'LogicalOperator', 'MethodExpression',
  'ObjectLiteral', 'OptionalChaining', 'Regex', 'StringLiteral', 'UnaryOperator', 'UpdateOperator'];
const quiet = new Proxy({}, { get: (_, k) => (String(k).startsWith('is') ? () => false : () => {}) });

const spec = JSON.parse(fs.readFileSync(specPath, 'utf8'));
const files = spec.map(({ file, ranges }) => ({
  name: file,
  content: fs.readFileSync(file, 'utf8'),
  // Stryker counts lines from 0; a range ends at the end of its last line.
  mutate: ranges.map(([a, b]) => ({ start: { line: a - 1, column: 0 }, end: { line: b - 1, column: Number.MAX_SAFE_INTEGER } })),
}));
const options = { plugins: null, excludedMutations: ALL.filter((m) => !KEEP.includes(m)), ignorers: [] };
const result = await new Instrumenter(quiet).instrument(files, options);
for (const f of result.files) {
  const out = /\.[cm]?tsx?$/.test(f.name) ? await disableTypeChecks(f, { plugins: null }) : f;
  // A start that lints its sources (a framework's build) must not refuse the instrumenter's code.
  fs.writeFileSync(f.name, `/* eslint-disable */\n${out.content}`);
}
const lines = Object.fromEntries(files.map((f) => [f.name, f.content.split('\n')]));
const mutants = result.mutants
  .filter((m) => m.status !== 'Ignored' && KEEP.includes(m.mutatorName))
  .map((m) => ({
    id: String(m.id),
    file: m.fileName,
    line: m.location.start.line + 1,
    mutator: m.mutatorName,
    replacement: m.replacement,
    original: (lines[m.fileName]?.[m.location.start.line] ?? '').trim(),
  }));
fs.writeFileSync(outPath, JSON.stringify(mutants, null, 1));
console.log(`${mutants.length} logic mutants in ${files.length} files`);
