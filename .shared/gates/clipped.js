// The pack's standard check of text cut off by its own box (W3C ACT rule 59br37), run inside a
// page by page-report.js (in the tests' own pages) and by standard.mjs (at every main screen
// size). An element that hides what overflows it, on one axis or both, cuts a text when that
// text shows partly inside its box and partly beyond the edge of an axis it clips: the rest of
// a sentence, a line, a word. Text wholly outside the box (a slide of a carousel, a panel folded
// away) is not cut: it is not shown at all, which is a choice, not a mistake. Only text a visitor
// could see counts (not hidden, not transparent), and only on an axis this element is what clips
// it: text inside a nearer box that hides or scrolls its overflow on that axis is that box's, and
// text whose positioning takes it out of this box (fixed, or absolute against a box outside it)
// is not clipped by it.
// Returns one line per element that cuts some text: `<tag> "<its text>"`.
function bddClipped() {
  const out = [];
  const hides = (v) => v === 'hidden' || v === 'clip';
  const all = document.body ? document.body.querySelectorAll('*') : [];
  for (const el of all) {
    const cs = getComputedStyle(el);
    const clipsX = hides(cs.overflowX) || cs.textOverflow === 'ellipsis';
    const clipsY = hides(cs.overflowY);
    if (!clipsX && !clipsY) continue;
    if (cs.display === 'none' || cs.visibility === 'hidden') continue;
    if (el.closest('[hidden],[aria-hidden="true"],[inert]')) continue;
    // A box of a pixel or less is the visually-hidden pattern (a skip link until focused).
    if (el.clientWidth <= 1 || el.clientHeight <= 1) continue;
    const box = el.getBoundingClientRect();
    const left = box.left + el.clientLeft, top = box.top + el.clientTop;
    const right = left + el.clientWidth, bottom = top + el.clientHeight;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let cut = false;
    for (let node = walker.nextNode(); node && !cut; node = walker.nextNode()) {
      if (!node.textContent.trim()) continue;
      const host = node.parentElement;
      if (!host || (host.checkVisibility && !host.checkVisibility({ visibilityProperty: true, opacityProperty: true }))) continue;
      // The axes on which `el` itself clips this text: not past a nearer box that hides or scrolls
      // its overflow there, nor out of `el` by positioning.
      let x = clipsX, y = clipsY;
      for (let a = host; a && a !== el && (x || y); a = a.parentElement) {
        const as = getComputedStyle(a);
        if (as.overflowX !== 'visible') x = false;
        if (as.overflowY !== 'visible') y = false;
        if (as.position === 'fixed') x = y = false;
        if (as.position === 'absolute') {
          let cb = a.parentElement;
          while (cb && cb !== el && getComputedStyle(cb).position === 'static') cb = cb.parentElement;
          // Its containing block is the first positioned box up from it: one outside `el` escapes its clipping.
          if (cb === el && getComputedStyle(el).position === 'static') x = y = false;
        }
      }
      if (!x && !y) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      let inside = false, beyond = false;
      for (const r of range.getClientRects()) {
        if (r.width < 1 || r.height < 1) continue;
        const showsX = r.right > left + 0.5 && r.left < right - 0.5;
        const showsY = r.bottom > top + 0.5 && r.top < bottom - 0.5;
        if (showsX && showsY) inside = true;
        if ((x && (r.left < left - 1 || r.right > right + 1)) || (y && (r.top < top - 1 || r.bottom > bottom + 1)))
          beyond = true;
      }
      cut = inside && beyond;
    }
    if (cut) out.push(`${el.tagName.toLowerCase()} "${(el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 60)}"`);
  }
  return out;
}
