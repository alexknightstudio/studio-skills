/* Site behaviour: the menu, the header colour over dark heroes,
   the fade-up on scroll, and the offerings hover. No libraries. */
(function () {
  // ---- menu ----
  var openBtn = document.querySelector('[data-menu-open]');
  var menu = document.querySelector('[data-menu]');
  var closeBtn = document.querySelector('[data-menu-close]');
  function setOpen(open) {
    if (!menu) return;
    menu.hidden = !open;
    if (openBtn) openBtn.setAttribute('aria-expanded', String(open));
    document.body.style.overflow = open ? 'hidden' : '';
    if (open && closeBtn) closeBtn.focus();
  }
  if (openBtn) openBtn.addEventListener('click', function () { setOpen(true); });
  if (closeBtn) closeBtn.addEventListener('click', function () { setOpen(false); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setOpen(false); });

  // ---- light header while a dark hero is behind it ----
  var hero = document.querySelector('.hero, .page-hero, .story-hero');
  function headerColour() {
    var over = hero && hero.getBoundingClientRect().bottom > 60;
    document.body.classList.toggle('nav-light', !!over);
  }
  headerColour();
  window.addEventListener('scroll', headerColour, { passive: true });

  // ---- fade-up on scroll ----
  var items = document.querySelectorAll('.fade-up');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add('in-view'); io.unobserve(en.target); }
      });
    }, { rootMargin: '0px 0px -8% 0px' });
    items.forEach(function (el) { io.observe(el); });
  } else {
    items.forEach(function (el) { el.classList.add('in-view'); });
  }

  // ---- offerings: hovering a line swaps the photos beside the list ----
  var left = document.querySelector('[data-offer-left]');
  var right = document.querySelector('[data-offer-right]');
  document.querySelectorAll('.offer-item').forEach(function (item) {
    item.addEventListener('mouseenter', function () {
      if (left && item.dataset.imgLeft) left.src = item.dataset.imgLeft;
      if (right && item.dataset.imgRight) right.src = item.dataset.imgRight;
    });
  });

  // ---- footer year ----
  var y = document.querySelector('[data-year]');
  if (y) y.textContent = new Date().getFullYear();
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
