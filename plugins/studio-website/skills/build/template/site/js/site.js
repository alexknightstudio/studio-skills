/* Site behaviour: the full-screen menu, the top bar that turns solid once you scroll past the
   opening photo, the fade-up on scroll, crossfading photo sets. No libraries.
   The site still works with this file missing: the bar scrolls away with the page and the
   menu opens and closes through plain links. */
(function () {
  var root = document.documentElement;
  root.classList.add('js');

  // ---- menu ----
  var openBtn = document.querySelector('[data-menu-open]');
  var menu = document.querySelector('[data-menu]');
  var closeBtn = document.querySelector('[data-menu-close]');
  function isOpen() { return root.classList.contains('menu-open'); }
  function setOpen(open) {
    if (!menu) return;
    root.classList.toggle('menu-open', open);
    if (openBtn) openBtn.setAttribute('aria-expanded', String(open));
    if (open && closeBtn) closeBtn.focus();
    if (!open && openBtn) openBtn.focus();
  }
  function press(el, fn) {
    if (!el) return;
    el.addEventListener('click', function (e) { e.preventDefault(); fn(); });
    el.addEventListener('keydown', function (e) { if (e.key === ' ') { e.preventDefault(); fn(); } });
  }
  press(openBtn, function () { setOpen(true); });
  press(closeBtn, function () { setOpen(false); });
  if (menu) {
    // arriving on a link that ends in #menu opens it the same way
    if (location.hash === '#menu') { history.replaceState(null, '', location.pathname + location.search); setOpen(true); }
    menu.querySelectorAll('a[href]').forEach(function (a) {
      if (a !== closeBtn) a.addEventListener('click', function () { root.classList.remove('menu-open'); });
    });
    document.addEventListener('keydown', function (e) {
      if (!isOpen()) return;
      if (e.key === 'Escape') { setOpen(false); return; }
      if (e.key !== 'Tab') return;
      // keep the Tab key inside the open menu
      var links = menu.querySelectorAll('a[href]');
      var first = links[0], last = links[links.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    });
  }

  // ---- top bar: see-through over an opening photo, solid once you scroll past it ----
  var bar = document.querySelector('.bar');
  var hero = document.querySelector('main > .hero:first-child, main > .st-post > .st-hero:first-child');
  if (bar && hero) {
    var queued = false;
    var sync = function () { queued = false; bar.classList.toggle('solid', window.scrollY > hero.offsetHeight - 70); };
    window.addEventListener('scroll', function () { if (!queued) { queued = true; requestAnimationFrame(sync); } }, { passive: true });
    window.addEventListener('resize', sync);
    sync();
  }

  // ---- fade-up on scroll ----
  var items = document.querySelectorAll('.fade-up');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add('in-view'); io.unobserve(e.target); }
      });
    }, { threshold: 0.1 });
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

  // ---- footer year ----
  document.querySelectorAll('[data-year]').forEach(function (y) { y.textContent = new Date().getFullYear(); });

  // ---- keep the big studio name on the home page inside the screen, however long it is ----
  var mark = document.querySelector('.hero-wordmark');
  function fitMark() {
    if (!mark || !mark.parentElement) return;
    mark.style.fontSize = '';
    mark.style.whiteSpace = '';
    var cs = getComputedStyle(mark.parentElement);
    var room = (mark.parentElement.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)) * 0.96;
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
