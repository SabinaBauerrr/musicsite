(() => {
  const toggle = document.querySelector('.mobile-menu-toggle');
  const panel = document.getElementById('mobile-menu-panel');
  if (!toggle || !panel) return;

  const header = toggle.closest('.header');
  const mobile = window.matchMedia('(max-width: 480px)');

  function setOpen(open, restoreFocus = false) {
    const expanded = mobile.matches && open;
    panel.classList.toggle('is-open', expanded);
    toggle.setAttribute('aria-expanded', String(expanded));
    toggle.setAttribute('aria-label', expanded ? 'Закрыть меню' : 'Открыть меню');
    if (restoreFocus && mobile.matches) toggle.focus();
  }

  header.classList.add('mobile-menu-enhanced');
  toggle.hidden = false;
  setOpen(false);

  toggle.addEventListener('click', () => {
    setOpen(toggle.getAttribute('aria-expanded') !== 'true');
  });
  panel.addEventListener('click', event => {
    if (event.target.closest('a')) setOpen(false);
  });
  document.addEventListener('click', event => {
    if (!header.contains(event.target)) setOpen(false);
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
      setOpen(false, true);
    }
  });

  const onResize = () => setOpen(false);
  if (mobile.addEventListener) mobile.addEventListener('change', onResize);
  else mobile.addListener(onResize);
  window.addEventListener('pageshow', onResize);
})();
