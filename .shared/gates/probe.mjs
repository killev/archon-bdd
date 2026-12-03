// What a page shows once loaded, for <pack>/.shared/gates/tests.py to tell whether a mutant
// changes anything: its accessibility tree and a screenshot, written beside each other.
// Uses the project's own Playwright, from tests/node_modules.
// Usage: node <pack>/.shared/gates/probe.mjs <url> <out-prefix>   (writes <out-prefix>.aria.txt and .png)
import { createRequire } from 'node:module';
import path from 'node:path';
import fs from 'node:fs';

const require = createRequire(path.resolve('tests/package.json'));
const { chromium } = require('@playwright/test');
const [url, out] = process.argv.slice(2);

const browser = await chromium.launch();
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForTimeout(500); // let load-time scripts and transitions settle
  fs.writeFileSync(`${out}.aria.txt`, await page.locator('body').ariaSnapshot());
  await page.screenshot({ path: `${out}.png`, animations: 'disabled' });
} finally {
  await browser.close();
}
