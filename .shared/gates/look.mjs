// One page of the reference at each size, for <pack>/.shared/gates/look.py page: what a visitor
// sees, with where it is. Uses the pack's own Playwright (BDD_PLAYWRIGHT).
// Usage: node look.mjs <base url> <path> '<sizes as JSON [[w, h], ...]>' <touch: 0|1>
// Prints one JSON object: {path, profile, sizes: [{size, seen, why?, title, width, height,
// truncated, changed, items: [...]}]}. Each item: {kind, tag, text, x, y, w, h, clipped?, moving?},
// x and y in CSS pixels from the page's top left; `cut` marks a text cut at its limit: a
// landmark's at 300 characters (its parts are listed on their own, each whole), any other at 20000.
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.BDD_PLAYWRIGHT);
const [base, path, sizesJson, touchArg] = process.argv.slice(2);
const sizes = JSON.parse(sizesJson);
const touch = touchArg === '1';
const MAX_ITEMS = 1500;
const LANDMARK_TEXT = 300; // a landmark's text is its parts', each listed on its own
const TEXT = 20000; // any other text is given whole up to this
const SIZE_SECONDS = 90;
// A page a browser is shown instead of the site: a bot check or a sign-in wall (generic words).
const NOT_ITSELF = /just a moment|attention required|verify you are (a )?human|access denied|are you a robot|captcha|checking your browser/i;

// What a visitor sees: landmarks, headings, controls, pictures and the blocks that hold text.
function read([max, landmarkMax, textMax]) {
  const kinds = [
    ['landmark', 'header, nav, main, footer, aside, [role=banner], [role=navigation], [role=main], [role=contentinfo], dialog[open], [role=dialog]'],
    ['heading', 'h1, h2, h3, h4, h5, h6, [role=heading]'],
    ['link', 'a[href]'],
    ['button', 'button, [role=button], input[type=submit], input[type=button]'],
    ['field', 'input:not([type=hidden]):not([type=submit]):not([type=button]), select, textarea'],
    ['picture', 'img, svg[role=img], [role=img], video, canvas'],
  ];
  const out = [];
  const seen = new Set();
  const holds = new Set(); // a heading or a control: the text inside it is its own
  const pageW = document.documentElement.scrollWidth, pageH = document.documentElement.scrollHeight;
  let truncated = false;
  // The part of an element a visitor can see: inside every ancestor that clips it and the page;
  // null when nothing of it shows (hidden, transparent, clipped away, collapsed).
  const visible = (el) => {
    if (el.checkVisibility && !el.checkVisibility({ opacityProperty: true, visibilityProperty: true, contentVisibilityAuto: true })) return null;
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1) return null;
    let [l, t, ri, b] = [r.left, r.top, r.right, r.bottom];
    for (let a = el.parentElement; a; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (Number(s.opacity) === 0) return null;
      if (s.overflowX !== 'visible') { const c = a.getBoundingClientRect(); l = Math.max(l, c.left); ri = Math.min(ri, c.right); }
      if (s.overflowY === 'hidden' || s.overflowY === 'clip') { const c = a.getBoundingClientRect(); t = Math.max(t, c.top); b = Math.min(b, c.bottom); }
    }
    l = Math.max(l, -scrollX); t = Math.max(t, -scrollY); ri = Math.min(ri, pageW - scrollX); b = Math.min(b, pageH - scrollY);
    if (ri - l <= 1 || b - t <= 1) return null; // a box of a pixel or less is hidden on purpose (a skip link)
    const clipped = Math.round(ri - l) < Math.round(r.width) || Math.round(b - t) < Math.round(r.height);
    return { x: Math.round(r.left + scrollX), y: Math.round(r.top + scrollY), w: Math.round(r.width), h: Math.round(r.height), ...(clipped ? { clipped: true } : {}) };
  };
  const text = (el, kind) => {
    const t = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('alt') || el.value || '').replace(/\s+/g, ' ').trim();
    const limit = kind === 'landmark' ? landmarkMax : textMax;
    return t.length > limit ? { text: t.slice(0, limit), cut: true } : { text: t };
  };
  const add = (el, kind) => {
    if (out.length >= max) { truncated = true; return; }
    const box = visible(el);
    if (!box) return;
    seen.add(el);
    out.push({ kind, tag: el.tagName.toLowerCase(), ...text(el, kind), ...box });
  };
  for (const [kind, sel] of kinds) {
    for (const el of document.querySelectorAll(sel)) {
      if (seen.has(el)) continue;
      add(el, kind);
      if (seen.has(el) && kind !== 'landmark' && kind !== 'picture') holds.add(el);
    }
  }
  // Blocks of text: an element with text of its own that is not inline inside another block (an
  // inline part belongs to its block), nor inside a heading or a control.
  for (const el of document.body ? document.body.querySelectorAll('*') : []) {
    if (seen.has(el)) continue;
    if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    let p = el.parentElement, inside = false;
    for (; p; p = p.parentElement) if (holds.has(p)) { inside = true; break; }
    if (inside) continue;
    if (getComputedStyle(el).display.startsWith('inline') && el.parentElement && seen.has(el.parentElement)) continue;
    add(el, 'text');
  }
  return { title: document.title, body: (document.body ? document.body.innerText : '').slice(0, 2000), width: pageW, height: pageH, truncated, items: out };
}

async function look(headless, size) {
  const [width, height] = size;
  const browser = await chromium.launch({ headless });
  try {
    const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1, ...(touch ? { isMobile: true, hasTouch: true } : {}) });
    const tab = await context.newPage();
    const answer = await tab.goto(base + path, { waitUntil: 'load', timeout: 60000 });
    const at = new URL(tab.url());
    const asked = new URL(base + path);
    const trim = (u) => (u.pathname.replace(/\/+$/, '') || '/') + u.search;
    if (!answer || !answer.ok()) return { seen: false, status: answer ? answer.status() : 0, why: `the page answered ${answer ? answer.status() : 'nothing'}` };
    if (at.origin !== asked.origin || trim(at) !== trim(asked)) return { seen: false, why: `the page went to ${at.origin}${at.pathname}${at.search}` };
    const title = await tab.title();
    if (NOT_ITSELF.test(title)) return { seen: false, status: 403, why: `a page in its place: "${title}"` };
    // Lazy content and entrance motion: scroll through once (at most 40 steps), back to the top, settle.
    await tab.evaluate(async () => {
      const end = document.documentElement.scrollHeight, step = Math.max(200, innerHeight / 2, end / 40);
      for (let y = 0; y < end; y += step) { scrollTo(0, y); await new Promise((r) => setTimeout(r, 120)); }
      scrollTo(0, 0);
    });
    await tab.waitForTimeout(1000);
    const first = await tab.evaluate(read, [MAX_ITEMS, LANDMARK_TEXT, TEXT]);
    await tab.waitForTimeout(500);
    const again = await tab.evaluate(read, [MAX_ITEMS, LANDMARK_TEXT, TEXT]);
    if (NOT_ITSELF.test(again.body.slice(0, 400))) return { seen: false, status: 403, why: 'a page in its place: a check of the browser' };
    // The same part in both reads: the n-th of its kind, tag and text.
    const key = (list) => { const n = {}; return list.map((i) => { const k = `${i.kind}|${i.tag}|${i.text}`; n[k] = (n[k] || 0) + 1; return `${k}#${n[k]}`; }); };
    const before = new Map(key(first.items).map((k, i) => [k, first.items[i]]));
    let changed = 0;
    key(again.items).forEach((k, i) => {
      const b = before.get(k), item = again.items[i];
      if (!b) { item.moving = true; changed++; return; }
      if (b.x !== item.x || b.y !== item.y || b.w !== item.w || b.h !== item.h) { item.moving = true; changed++; }
      before.delete(k);
    });
    changed += before.size;
    const viewport = tab.viewportSize();
    const { body, ...rest } = again;
    return { seen: true, viewport: `${viewport.width}x${viewport.height}`, changed, ...rest };
  } finally {
    await browser.close().catch(() => {});
  }
}

const timed = (p) => Promise.race([p, new Promise((r) => setTimeout(() => r({ seen: false, why: `no answer within ${SIZE_SECONDS} s` }), SIZE_SECONDS * 1000))]);
const out = [];
for (const size of sizes) {
  let r;
  try {
    r = await timed(look(true, size));
  } catch (e) {
    r = { seen: false, why: String(e.message || e).split('\n')[0] };
  }
  // A page that answers a headless browser with a check (403, 429, 503) may answer a visible one;
  // where none can open, the headless answer stands.
  if (!r.seen && [403, 429, 503].includes(r.status)) {
    try {
      const v = await timed(look(false, size));
      r = v.seen ? { ...v, headless_said: r.why } : { ...r, visible_said: v.why };
    } catch (e) {
      r = { ...r, visible_said: String(e.message || e).split('\n')[0] };
    }
  }
  out.push({ size: `${size[0]}x${size[1]}`, ...r });
}
console.log(JSON.stringify({ path, profile: touch ? 'touch' : 'viewport only', sizes: out }));
process.exit(0);
