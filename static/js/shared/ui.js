/** Shared splash, navigation, dialog, and notification behavior. */
(function () {
  'use strict';

  const { store, keys, dom } = window.Trashbolt;
  const page = document.body.dataset.page;
  const prefersReducedMotion = () => Boolean(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  // Show the startup splash once per tab and hide it if loading stalls.
  (function startSplash() {
    const splash = dom.byId('tb-startup-screen');
    if (!splash) return;

    const isFirstVisit = !store.session.get(keys.STARTUP_SEEN, false);
    store.session.set(keys.STARTUP_SEEN, true);
    if (!isFirstVisit) return;

    const MAX_WAIT_MS = 1900;
    const minimumMs = prefersReducedMotion() ? 80 : 300;
    const startedAt = Date.now();
    let finished = false;

    splash.setAttribute('aria-hidden', 'false');
    splash.classList.add('is-visible');

    const finish = () => {
      if (finished) return;
      finished = true;
      window.clearTimeout(fallbackTimer);
      window.setTimeout(() => {
        splash.classList.remove('is-visible');
        splash.setAttribute('aria-hidden', 'true');
      }, Math.max(0, minimumMs - (Date.now() - startedAt)));
    };

    const icon = splash.querySelector('img');
    if (icon) icon.addEventListener('error', () => { icon.hidden = true; }, { once: true });

    const fallbackTimer = window.setTimeout(finish, MAX_WAIT_MS);
    if (document.readyState === 'complete') window.setTimeout(finish, prefersReducedMotion() ? 0 : 60);
    else window.addEventListener('load', finish, { once: true });
  })();

  // Resize auth pages to fit above the mobile keyboard.
  if (/^(signup|signin|otp)$/.test(page) && window.visualViewport) {
    const KEYBOARD_THRESHOLD_PX = 120;
    const syncAuthViewport = () => {
      const height = Math.round(window.visualViewport.height);
      document.documentElement.style.setProperty('--tb-visual-height', height + 'px');
      document.body.classList.toggle('tb-viewport-reduced', height < window.innerHeight - KEYBOARD_THRESHOLD_PX);
    };
    syncAuthViewport();
    window.visualViewport.addEventListener('resize', syncAuthViewport);
    window.addEventListener('resize', syncAuthViewport);
  }

  // Highlight the current page or its parent section in navigation.
  const CURRENT_SECTION_BY_PAGE = { home: 'home', services: 'services', profile: 'profile' };
  const PARENT_SECTION_BY_PAGE = {
    'collection-details': 'services',
    'review-and-payment': 'services',
    'payment-result': 'services',
    'my-bookings': 'home',
    'booking-details': 'home',
    notifications: 'home'
  };
  const SECTION_KEYS = ['home', 'services', 'profile'];

  /** Get a link's section from its data attribute or URL. */
  function sectionOfLink(link) {
    const declared = link.getAttribute('data-nav-key');
    if (SECTION_KEYS.includes(declared)) return declared;
    const target = (link.getAttribute('href') || '').split(/[?#]/)[0].toLowerCase();
    return SECTION_KEYS.find((section) => new RegExp('(^|/)' + section + '\\.html$').test(target)) || null;
  }

  (function setActiveNavigation() {
    const currentSection = CURRENT_SECTION_BY_PAGE[page] || null;
    const activeSection = currentSection || PARENT_SECTION_BY_PAGE[page] || null;
    const selector = 'nav[aria-label="Application navigation"] a[href], nav[aria-label="Bottom navigation"] a[href]';

    document.querySelectorAll(selector).forEach((link) => {
      const section = sectionOfLink(link);
      if (!section) return;
      const selected = section === activeSection;
      const inMobilePill = link.closest('nav').getAttribute('aria-label') === 'Bottom navigation';

      if (inMobilePill) {
        link.setAttribute('data-nav-active', selected ? 'true' : 'false');
        link.classList.toggle('tb-mobile-nav__item--active', selected);
        link.classList.toggle('tb-mobile-nav__item--parent', selected && !currentSection);
      } else {
        link.classList.toggle('bg-primary-container', selected);
        link.classList.toggle('text-primary', selected);
        link.classList.toggle('text-on-surface-variant', !selected);
      }

      if (currentSection === section) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });
  })();

  // Manage focus, Escape, and backdrop clicks for in-page dialogs.
  const DIALOG_SELECTOR = '[role="dialog"][aria-modal="true"]';
  // Leave dialogs that are initially visible to their page-specific code.
  const managedDialogs = Array.from(document.querySelectorAll(DIALOG_SELECTOR)).filter((dialog) => dialog.classList.contains('hidden'));
  const FOCUSABLE_SELECTOR = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
  const CLOSE_CONTROL_SELECTOR = '[data-modal-close], button[aria-label*="Close"], button[id*="close"], button[id^="cancel-"]';
  const returnFocusTo = new WeakMap();

  const openDialogs = () => managedDialogs.filter((dialog) => !dialog.classList.contains('hidden'));

  function moveFocusInto(dialog) {
    if (!returnFocusTo.has(dialog)) returnFocusTo.set(dialog, document.activeElement);
    const first = dialog.querySelector(FOCUSABLE_SELECTOR);
    if (first) {
      first.focus();
    } else {
      dialog.setAttribute('tabindex', '-1');
      dialog.focus();
    }
  }

  const dialogObserver = new MutationObserver((mutations) => {
    mutations.forEach(({ target: dialog }) => {
      if (dialog.classList.contains('hidden')) {
        const previous = returnFocusTo.get(dialog);
        returnFocusTo.delete(dialog);
        if (previous && previous.isConnected) previous.focus();
      } else {
        moveFocusInto(dialog);
      }
    });
  });
  managedDialogs.forEach((dialog) => {
    dialogObserver.observe(dialog, { attributes: true, attributeFilter: ['class'] });
  });

  document.addEventListener('keydown', (event) => {
    const dialogs = openDialogs();
    const dialog = dialogs[dialogs.length - 1];
    if (!dialog) return;

    if (event.key === 'Escape') {
      event.preventDefault();
      const closeControl = dialog.querySelector(CLOSE_CONTROL_SELECTOR);
      if (closeControl) closeControl.click();
      else dialog.classList.add('hidden');
      return;
    }

    if (event.key === 'Tab') {
      const focusable = Array.from(dialog.querySelectorAll(FOCUSABLE_SELECTOR)).filter((item) => item.offsetParent !== null);
      if (!focusable.length) {
        event.preventDefault();
        dialog.focus();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && (document.activeElement === first || !dialog.contains(document.activeElement))) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
  });

  document.addEventListener('click', (event) => {
    if (managedDialogs.includes(event.target)) event.target.classList.add('hidden');
  });

  // Route the notifications button to the bookings page.
  const bell = dom.byId('notifications-btn');
  if (bell && bell.tagName === 'BUTTON') {
    bell.addEventListener('click', () => { window.location.href = '../bookings/notifications.html'; });
  }
})();
