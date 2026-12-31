(function () {
  'use strict';

  document.addEventListener('click', function (event) {
    const target = event.target;
    if (!(target instanceof Element)) return;

    const link = target.closest('a[data-history-back]');
    if (!link || event.defaultPrevented || event.button !== 0
      || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
      return;
    }

    let referrer;
    try {
      referrer = new URL(document.referrer);
    } catch (_) {
      return;
    }

    if (referrer.origin !== window.location.origin
      || referrer.href === window.location.href) {
      return;
    }

    event.preventDefault();
    window.history.back();
  });
})();
