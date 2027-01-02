/* On-this-page contents: highlights the section in view and pins a clicked item until the
   reader scrolls by hand. Expects a <nav class="toc"> whose links point at element ids. */
(function () {
  var links = Array.prototype.slice.call(document.querySelectorAll('.toc a'));
  var targets = links.map(function (a) { return document.querySelector(a.getAttribute('href')); });
  var ticking = false;
  var pinned = -1;                       // set by a click, cleared when the reader scrolls by hand

  /* On a phone the contents are a bar under the top bar (see style.css): this button shows the
     section in view and opens the list. On a wide screen it is hidden and the list is always open. */
  var nav = document.querySelector('.toc'), btn = null, curLabel = null;
  function open(on) {
    nav.classList.toggle('is-open', on);
    btn.setAttribute('aria-expanded', on ? 'true' : 'false');
  }
  if (nav && links.length) {
    btn = document.createElement('button');
    btn.type = 'button'; btn.className = 'toc-toggle';
    btn.setAttribute('aria-expanded', 'false');
    btn.innerHTML = '<span class="toc-k">On this page</span><span class="toc-cur"></span>' +
      '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 4l4 4 4-4"/></svg>';
    curLabel = btn.querySelector('.toc-cur');
    nav.insertBefore(btn, nav.firstChild);
    btn.addEventListener('click', function () { open(!nav.classList.contains('is-open')); });
    document.addEventListener('click', function (e) { if (!nav.contains(e.target)) open(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') open(false); });
  }

  function mark(cur) {
    if (curLabel) curLabel.textContent = links[cur] ? links[cur].textContent : '';
    links.forEach(function (a, i) {
      a.classList.toggle('is-active', i === cur);
      if (i === cur) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current');
    });
  }
  var header = document.querySelector('.topbar');
  function update() {
    ticking = false;
    if (header) header.classList.toggle('scrolled', window.scrollY > 8);
    if (pinned >= 0) { mark(pinned); return; }
    var cur = -1;                        // above the first section nothing is lit
    targets.forEach(function (t, i) {
      if (t && t.getBoundingClientRect().top <= 120) cur = i;
    });
    /* At the very bottom, the last section wins -- but only on a page that actually scrolls and
       has been scrolled. A short page fits on one screen, where "bottom" is also "top", and the
       last item would light up as soon as it opened. */
    var doc = document.documentElement;
    if (doc.scrollHeight > window.innerHeight + 40 && window.pageYOffset > 0 &&
        window.innerHeight + window.pageYOffset >= doc.scrollHeight - 4) cur = links.length - 1;
    mark(cur);
  }
  /* A short timer rather than requestAnimationFrame: rAF is paused while a page is hidden, and a
     lost callback would leave `ticking` true for good, so scrolling would stop updating the list. */
  function schedule() {
    if (!ticking) { ticking = true; setTimeout(update, 40); }
  }

  /* Service and Skills are short, so the page cannot always scroll far enough to put
     the clicked section at the top and the bottom rule would hand the highlight to the
     last item. Keep the clicked item lit until the reader scrolls on their own. */
  links.forEach(function (a, i) {
    a.addEventListener('click', function () { pinned = i; mark(i); if (btn) open(false); });
  });
  ['wheel', 'touchmove'].forEach(function (ev) {
    window.addEventListener(ev, function () { pinned = -1; }, { passive: true });
  });
  window.addEventListener('keydown', function (e) {
    if (/^(ArrowUp|ArrowDown|PageUp|PageDown|Home|End| )$/.test(e.key)) pinned = -1;
  });

  window.addEventListener('scroll', schedule, { passive: true });
  window.addEventListener('resize', schedule);
  update();
})();

/* Top bar on a phone: the page links scroll sideways. Keep the bar where the reader left it when
   they move to another page, instead of snapping back to the left edge; on a first visit, make
   sure the current page's link is in view. */
(function () {
  var bar = document.querySelector('.topbar .nav');
  if (!bar) return;
  var KEY = 'navScrollLeft', saved = null;
  try { saved = sessionStorage.getItem(KEY); } catch (e) {}
  var cur = bar.querySelector('[aria-current="page"]');
  if (saved !== null) bar.scrollLeft = +saved;
  if (cur) {
    var b = bar.getBoundingClientRect(), c = cur.getBoundingClientRect();
    if (c.left < b.left + 8 || c.right > b.right - 8) {
      bar.scrollLeft += c.left - b.left - (b.width - c.width) / 2;
    }
  }
  function keep() { try { sessionStorage.setItem(KEY, bar.scrollLeft); } catch (e) {} }
  bar.addEventListener('scroll', keep, { passive: true });
  window.addEventListener('pagehide', keep);
})();
