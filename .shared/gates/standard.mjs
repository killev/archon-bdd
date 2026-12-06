// The pack's standard checks at every main screen size, for <pack>/.shared/gates/tests.py final: each
// page the UI tests opened (page-report.js told the gates' proxy), loaded afresh at each size,
// no text cut off by its own box (clipped.js). A page that does not answer 2xx at its own
// address when loaded afresh (it needs a sign-in or data the tests set up) is not read here:
// page-report.js read it in the tests' own state. Uses the project's own Playwright, from
// tests/node_modules.
// Usage: node <pack>/.shared/gates/standard.mjs <base url> '<pages as JSON>' '<sizes as JSON [[w, h], ...]>'
// Prints a JSON object: {cut: [{page, size, what}], unread: [page]}.
import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const require = createRequire(path.resolve('tests/package.json'));
const { chromium } = require('@playwright/test');
const clipped = fs.readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), 'clipped.js'), 'utf8');
const [base, pagesJson, sizesJson] = process.argv.slice(2);
const pages = JSON.parse(pagesJson);
const sizes = JSON.parse(sizesJson);
const TABS = 6;

const browser = await chromium.launch();
const cut = [];
const unread = new Set();
try {
  for (const [width, height] of sizes) {
    const touch = width < 1200;
    const context = await browser.newContext({ viewport: { width, height }, isMobile: touch, hasTouch: touch, deviceScaleFactor: 1 });
    try {
      // Several pages at once (each in its own tab), so a suite that opened many pages stays in time.
      const queue = pages.filter((page) => !unread.has(page));
      const one = async (page) => {
        const tab = await context.newPage();
        try {
          const answer = await tab.goto(base + page, { waitUntil: 'load' });
          const at = new URL(tab.url());
          if (!answer || !answer.ok() || at.pathname + at.search !== page) {
            unread.add(page);
            return;
          }
          // Let load-time scripts and entrance transitions settle; read twice, keep what is cut both times.
          await tab.waitForTimeout(1000);
          const read = () => tab.evaluate((src) => (0, eval)(`${src}; bddClipped()`), clipped);
          const first = await read();
          await tab.waitForTimeout(500);
          const again = await read();
          for (const what of first.filter((x) => again.includes(x))) cut.push({ page, size: `${width}×${height}`, what });
        } finally {
          await tab.close();
        }
      };
      const workers = Array.from({ length: Math.min(TABS, queue.length) }, async () => {
        for (let page = queue.shift(); page !== undefined; page = queue.shift()) await one(page);
      });
      await Promise.all(workers);
    } finally {
      await context.close();
    }
  }
} finally {
  await browser.close();
}
console.log(JSON.stringify({ cut, unread: [...unread] }));
