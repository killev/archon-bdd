// Put at the top of every page by the gates' proxy while `tests.py final` runs the UI tests
// (after clipped.js): each page the tests open, and each view a page shows by changing its
// address itself, reports its address at once and then the text cut off in it, in the tests'
// own state (signed in, at their window size): it reads 0.3 s and 0.8 s after the page loaded or
// changed, and reports only what is cut both times, so a transition on its way is not taken for
// a mistake; a page a test leaves sooner is read only at every size, afresh. It changes nothing
// in the page.
(() => {
  // Synchronous, so a report reaches the gates even when a test closes the page right after.
  const send = (body) => {
    try {
      const x = new XMLHttpRequest();
      x.open('POST', '/__bdd/page', false);
      x.send(JSON.stringify(body));
    } catch {}
  };
  const here = () => location.pathname + location.search;
  const look = () => {
    const first = bddClipped();
    setTimeout(() => {
      const again = bddClipped();
      const cut = first.filter((x) => again.includes(x));
      if (cut.length) send({ url: here(), size: [innerWidth, innerHeight], cut });
    }, 500);
  };
  const soon = () => {
    send({ url: here(), size: [innerWidth, innerHeight], cut: [] });
    setTimeout(look, 300);
  };
  addEventListener('load', soon);
  addEventListener('popstate', soon);
  for (const name of ['pushState', 'replaceState']) {
    const original = history[name];
    history[name] = function (...args) {
      const result = original.apply(this, args);
      soon();
      return result;
    };
  }
})();
