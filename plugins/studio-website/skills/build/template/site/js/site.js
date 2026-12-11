/* Site behaviour: the menu, header marks that stay readable over any section,
   the fade-up on scroll, crossfading photo sets, and the offerings hover. No libraries. */
(function () {
  // ---- menu ----
  var openBtn = document.querySelector('[data-menu-open]');
  var menu = document.querySelector('[data-menu]');
  var closeBtn = document.querySelector('[data-menu-close]');
  var brand = document.querySelector('[data-brand]');
  function setOpen(open) {
    if (!menu) return;
    menu.hidden = !open;
    if (openBtn) openBtn.setAttribute('aria-expanded', String(open));
    document.body.style.overflow = open ? 'hidden' : '';
    if (open && closeBtn) closeBtn.focus();
    if (!open) syncMarks();
  }
  if (openBtn) openBtn.addEventListener('click', function () { setOpen(true); });
  if (closeBtn) closeBtn.addEventListener('click', function () { setOpen(false); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setOpen(false); });

  // ---- keep the menu button and the corner mark visible over whatever is behind them ----
  // Looks at what sits under each one and turns it white over dark photos and bands, black over light ones.
  function isDark(el) {
    if (el.tagName === 'VIDEO' || el.tagName === 'IMG') return true;
    var m = getComputedStyle(el).backgroundColor.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    var p = m[1].split(',').map(Number);
    if ((p.length > 3 ? p[3] : 1) === 0) return null;
    return 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2] < 140;
  }
  function syncOne(mark) {
    if (!mark || !document.elementsFromPoint) return;
    var r = mark.getBoundingClientRect();
    var stack = document.elementsFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    for (var i = 0; i < stack.length; i++) {
      var el = stack[i];
      if (el === mark || mark.contains(el)) continue;
      var d = isDark(el);
      if (d !== null) { mark.classList.toggle('light', d); return; }
    }
  }
  function syncMarks() {
    if (menu && !menu.hidden) return;
    syncOne(openBtn);
    syncOne(brand);
  }
  var queued = false;
  function onScroll() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(function () { queued = false; syncMarks(); });
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onScroll);
  window.addEventListener('load', syncMarks);
  syncMarks();

  // ---- fade-up on scroll ----
  var items = document.querySelectorAll('.fade-up');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add('in-view'); io.unobserve(e.target); }
      });
    }, { threshold: 0.12 });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add('in-view'); });
  }

  // ---- crossfading photo sets: any element with data-slides and more than one photo inside ----
  var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.querySelectorAll('[data-slides]').forEach(function (set, n) {
    var slides = set.querySelectorAll('img');
    if (!slides.length) return;
    if (!set.querySelector('img.active')) slides[0].classList.add('active');
    if (slides.length < 2 || still) return;
    var i = 0;
    setInterval(function () {
      slides[i].classList.remove('active');
      i = (i + 1) % slides.length;
      slides[i].classList.add('active');
    }, 4200 + n * 600);
  });

  // ---- offerings: hovering a line swaps the two side photos ----
  var left = document.querySelector('[data-offer-left]');
  var right = document.querySelector('[data-offer-right]');
  function swap(img, src) {
    if (!img || !src || img.getAttribute('src') === src) return;
    img.style.opacity = '0';
    setTimeout(function () { img.setAttribute('src', src); img.style.opacity = '1'; }, 220);
  }
  document.querySelectorAll('.offer-item').forEach(function (item) {
    function show() { swap(left, item.getAttribute('data-img-left')); swap(right, item.getAttribute('data-img-right')); }
    item.addEventListener('mouseenter', show);
    item.addEventListener('focus', show);
  });

  // ---- reviews: arrows and dots step through the quotes ----
  document.querySelectorAll('[data-reviews]').forEach(function (box) {
    var quotes = box.querySelectorAll('[data-review]');
    var dots = box.querySelectorAll('[data-review-dot]');
    if (quotes.length < 2) return;
    var at = 0;
    function go(n) {
      at = (n + quotes.length) % quotes.length;
      quotes.forEach(function (q, k) { q.classList.toggle('active', k === at); });
      dots.forEach(function (d, k) { d.classList.toggle('active', k === at); });
    }
    var prev = box.querySelector('[data-review-prev]');
    var next = box.querySelector('[data-review-next]');
    if (prev) prev.addEventListener('click', function () { go(at - 1); });
    if (next) next.addEventListener('click', function () { go(at + 1); });
    dots.forEach(function (d, k) { d.addEventListener('click', function () { go(k); }); });
  });

  // ---- footer year ----
  document.querySelectorAll('[data-year]').forEach(function (y) { y.textContent = new Date().getFullYear(); });

  // ---- keep the big studio name on the home page inside the screen, however long it is ----
  var mark = document.querySelector('.hero-wordmark');
  function fitMark() {
    if (!mark || !mark.parentElement) return;
    mark.style.fontSize = '';
    mark.style.whiteSpace = '';
    var room = mark.parentElement.clientWidth * 0.9;
    var need = mark.scrollWidth;
    if (need <= room || room <= 0) return;
    var size = parseFloat(getComputedStyle(mark).fontSize) * room / need;
    if (size < 30) { size = 30; mark.style.whiteSpace = 'normal'; }
    mark.style.fontSize = Math.floor(size) + 'px';
  }
  fitMark();
  window.addEventListener('resize', fitMark);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fitMark);
})();
