// The pack's standard check of text cut off by its own box (W3C ACT rule 59br37), run inside a
// page by page-report.js (in the tests' own pages) and by standard.mjs (at every main screen
// size). An element that hides what overflows it, on one axis or both, cuts a text when that
// text shows partly inside its box and partly beyond the edge of an axis it clips: the rest of
// a sentence, a line, a word. Text wholly outside the box (a slide of a carousel, a panel folded
// away) is not cut: it is not shown at all, which is a choice, not a mistake.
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
      const range = document.createRange();
      range.selectNodeContents(node);
      let inside = false, beyond = false;
      for (const r of range.getClientRects()) {
        if (r.width < 1 || r.height < 1) continue;
        const showsX = r.right > left + 0.5 && r.left < right - 0.5;
        const showsY = r.bottom > top + 0.5 && r.top < bottom - 0.5;
        if (showsX && showsY) inside = true;
        if ((clipsX && (r.left < left - 1 || r.right > right + 1)) || (clipsY && (r.top < top - 1 || r.bottom > bottom + 1)))
          beyond = true;
      }
      cut = inside && beyond;
    }
    if (cut) out.push(`${el.tagName.toLowerCase()} "${(el.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 60)}"`);
  }
  return out;
}
