/**
 * Landing page (index.html): mobile navigation drawer, FAQ accordion and the
 * legal-information dialog.
 */
(function () {
  'use strict';

  const { byId } = window.Trashbolt.dom;

  /* ------------------------------------------------------------------------
   * Mobile navigation drawer (below the 1024px desktop breakpoint)
   *
   * While open: the page behind is made inert and scroll-locked, focus is
   * trapped in the drawer, Escape / backdrop / any link closes it, and focus
   * returns to the menu button. Resizing up to desktop closes it too.
   * ---------------------------------------------------------------------- */
  const toggle = byId('mobile-menu-toggle');
  const overlay = byId('mobile-menu-overlay');
  const backdrop = byId('mobile-menu-backdrop');
  const panel = byId('mobile-menu-panel');
  const icon = byId('mobile-menu-icon');
  const FOCUSABLE = 'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])';

  if (toggle && overlay && panel && icon) {
    const desktopQuery = window.matchMedia('(min-width: 1024px)');
    let isOpen = false;
    let inertBackup = [];
    let bodyOverflowBefore = '';

    /** Makes everything except the drawer inert, remembering prior state. */
    function setBackgroundInert(makeInert) {
      if (!makeInert) {
        inertBackup.forEach(([element, previous]) => { element.inert = previous; });
        inertBackup = [];
        return;
      }
      const markInert = (element) => {
        inertBackup.push([element, element.inert]);
        element.inert = true;
      };
      const shell = overlay.parentElement.parentElement;
      Array.from(document.body.children).forEach((element) => { if (!element.contains(overlay)) markInert(element); });
      if (shell) Array.from(shell.children).forEach((element) => { if (element !== overlay.parentElement) markInert(element); });
      Array.from(toggle.parentElement.children).forEach((element) => { if (element !== toggle) markInert(element); });
    }

    function setMenuOpen(open, restoreFocus = true) {
      if (open === isOpen) return;
      isOpen = open;

      overlay.classList.toggle('pointer-events-none', !open);
      overlay.classList.toggle('pointer-events-auto', open);
      overlay.classList.toggle('opacity-0', !open);
      overlay.classList.toggle('opacity-100', open);
      overlay.setAttribute('aria-hidden', open ? 'false' : 'true');
      overlay.inert = !open;
      panel.classList.toggle('translate-x-full', !open);
      panel.classList.toggle('translate-x-0', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
      toggle.classList.toggle('tb-menu-toggle-open', open);
      icon.className = open ? 'bi bi-x-lg text-2xl' : 'bi bi-list text-2xl';

      if (open) {
        bodyOverflowBefore = document.body.style.overflow;
        document.body.style.overflow = 'hidden';
        setBackgroundInert(true);
        window.requestAnimationFrame(() => {
          const firstControl = panel.querySelector('a[href], button:not([disabled])');
          (firstControl || panel).focus();
        });
      } else {
        setBackgroundInert(false);
        document.body.style.overflow = bodyOverflowBefore;
        if (restoreFocus) toggle.focus();
      }
    }

    toggle.addEventListener('click', () => setMenuOpen(!isOpen));
    if (backdrop) backdrop.addEventListener('click', () => setMenuOpen(false));
    document.querySelectorAll('.mobile-nav-link').forEach((link) => link.addEventListener('click', () => setMenuOpen(false)));

    document.addEventListener('keydown', (event) => {
      if (!isOpen) return;
      if (event.key === 'Escape') {
        event.preventDefault();
        setMenuOpen(false);
        return;
      }
      if (event.key !== 'Tab') return;

      const focusable = Array.from(panel.querySelectorAll(FOCUSABLE))
        .filter((element) => !element.closest('[inert]') && element.offsetParent !== null);
      if (!focusable.length) {
        event.preventDefault();
        panel.focus();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const outside = !panel.contains(document.activeElement);
      if (event.shiftKey && (document.activeElement === first || outside)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (document.activeElement === last || outside)) {
        event.preventDefault();
        first.focus();
      }
    });

    desktopQuery.addEventListener('change', (event) => {
      if (!event.matches || !isOpen) return;
      setMenuOpen(false, false);
      const firstDesktopLink = document.querySelector('nav[aria-label="Primary navigation"] a');
      if (firstDesktopLink) firstDesktopLink.focus();
    });
  }

  /* ------------------------------------------------------------------------
   * FAQ accordion — each trigger toggles the panel named by aria-controls.
   * ---------------------------------------------------------------------- */
  document.querySelectorAll('.faq-trigger').forEach((trigger) => {
    trigger.addEventListener('click', () => {
      const wasExpanded = trigger.getAttribute('aria-expanded') === 'true';
      const faqPanel = byId(trigger.getAttribute('aria-controls'));
      const chevron = trigger.querySelector('.faq-chevron');

      trigger.setAttribute('aria-expanded', wasExpanded ? 'false' : 'true');
      if (faqPanel) faqPanel.classList.toggle('hidden', wasExpanded);
      if (chevron) chevron.classList.toggle('rotate-180', !wasExpanded);
    });
  });

})();
