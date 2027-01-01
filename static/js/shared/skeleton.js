/** Shared loading placeholders for page regions with local data. */
(function () {
  'use strict';

  const SAFETY_RELEASE_MS = 2200;
  const MAX_FINISH_DELAY_MS = 280;

  const repeat = (count, markup) => markup.repeat(count);
  const line = (width, extra) => '<i class="tb-sk-line w-' + width + (extra ? ' ' + extra : '') + '"></i>';
  const stack = (...lines) => '<span class="tb-sk-stack">' + lines.join('') + '</span>';
  const row = (left, right) => '<div class="tb-sk-review-row">' + left + right + '</div>';
  const timelineRow = () => '<div class="tb-sk-timeline-row"><i class="tb-sk-circle tb-sk-circle-sm"></i>' + stack(line(52), line(68)) + '</div>';
  const BUTTON = '<i class="tb-sk-button"></i>';
  const CIRCLE = '<i class="tb-sk-circle"></i>';

  const TEMPLATES = {
    'home-upcoming':
      '<div class="tb-sk-home-upcoming"><div class="tb-sk-stack">' + line(42) + line(64) + line(86) + '</div>' + BUTTON + '</div>',
    'home-services':
      '<div class="tb-sk-service-grid">' +
        repeat(3, '<div class="tb-sk-service">' + CIRCLE + stack(line(68), line(86)) + '</div>') +
      '</div>',
    'home-recent':
      '<div class="tb-sk-list">' +
        repeat(3, '<div class="tb-sk-list-row">' + stack(line(52), line(32)) + line(24) + '</div>') +
      '</div>',
    'service-cards':
      '<div class="tb-sk-service-cards">' +
        repeat(3, '<div class="tb-sk-service-card"><i class="tb-sk-circle tb-sk-circle-lg"></i><span class="tb-sk-line w-52"></span><span class="tb-sk-line w-86"></span><span class="tb-sk-line w-68"></span>' + BUTTON + '</div>') +
      '</div>',
    'profile-info':
      '<div class="tb-sk-profile-grid">' + repeat(3, stack(line(32), line(68, 'tb-sk-line-lg'))) + '</div>',
    'profile-addresses':
      '<div class="tb-sk-address-list">' +
        repeat(2, '<div class="tb-sk-address-card">' + stack(line(32), line(68), line(52)) + '<span class="tb-sk-actions">' + line(24) + line(24) + '</span></div>') +
      '</div>',
    'collection-summary':
      '<div class="tb-sk-collection-summary">' + CIRCLE + stack(line(42), line(68, 'tb-sk-line-lg')) + line(32) + '</div>',
    'collection-service':
      line(68, 'tb-sk-line-lg'),
    'collection-addresses':
      '<div class="tb-sk-address-options">' +
        repeat(3, '<div class="tb-sk-address-option"><i class="tb-sk-radio"></i>' + stack(line(32), line(68)) + '</div>') +
      '</div>',
    'review-summary':
      '<div class="tb-sk-review-rows">' + repeat(5, row(line(32), line(52))) + '</div>',
    'payment-summary':
      '<div class="tb-sk-payment-rows">' + row(line(32), line(24)) + row(line(42, 'tb-sk-line-lg'), line(32, 'tb-sk-line-lg')) + '</div>',
    'payment-result':
      '<div class="tb-sk-result"><i class="tb-sk-circle tb-sk-circle-xl"></i>' + line(52, 'tb-sk-line-lg') + line(86) + line(68) +
        '<div class="tb-sk-result-rows">' + repeat(3, row(line(32), line(42))) + '</div>' + BUTTON + '</div>',
    'bookings-list':
      '<div class="tb-sk-booking-grid">' +
        repeat(3,
          '<div class="tb-sk-booking-card"><div class="tb-sk-booking-heading">' + stack(line(52), line(32)) + line(24) + '</div>' +
            repeat(4, row(line(32), line(42))) + BUTTON + '</div>') +
      '</div>',
    'booking-details':
      '<div class="tb-sk-details-grid">' +
        '<div class="tb-sk-details-card">' + line(52, 'tb-sk-line-lg') + repeat(4, timelineRow()) + '</div>' +
        '<div class="tb-sk-details-card">' + line(52, 'tb-sk-line-lg') + repeat(4, row(line(32), line(52))) + '</div>' +
        '<div class="tb-sk-details-card">' + line(52, 'tb-sk-line-lg') + repeat(3, row(line(32), line(42))) + '</div>' +
      '</div>',
    'booking-status':
      line(52),
    'booking-reference':
      line(68),
    'booking-timeline':
      '<div class="tb-sk-timeline">' + repeat(5, timelineRow()) + '</div>',
    'booking-info':
      '<div class="tb-sk-info">' + repeat(5, row(line(32), line(52))) + '</div>',
    'notifications-list':
      '<div class="tb-sk-notifications">' +
        repeat(5, '<div class="tb-sk-notification-row">' + CIRCLE + stack(line(52), line(86), line(32)) + '</div>') +
      '</div>'
  };

  function showSkeletons() {
    document.querySelectorAll('[data-skeleton-template]').forEach((region) => {
      const type = region.getAttribute('data-skeleton-template');
      if (!TEMPLATES[type] || region.querySelector(':scope > .tb-skeleton-view')) return;

      region.classList.add('tb-skeleton-region', 'tb-skeleton-active');
      region.setAttribute('aria-busy', 'true');

      const view = document.createElement('div');
      view.className = 'tb-skeleton-view tb-sk-' + type;
      view.setAttribute('aria-hidden', 'true');
      view.innerHTML = TEMPLATES[type];

      const status = document.createElement('span');
      status.className = 'tb-skeleton-status visually-hidden';
      status.setAttribute('role', 'status');
      status.textContent = 'Loading ' + (region.getAttribute('data-skeleton-label') || 'content');

      region.append(view, status);
    });
  }

  /** Remove loading placeholders from a group after its content is ready. */
  function finishLoading(group, delayMs = 180) {
    const regions = Array.from(document.querySelectorAll('[data-skeleton-group]'))
      .filter((region) => group === '*' || region.getAttribute('data-skeleton-group') === group);
    const reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const delay = reduceMotion ? 0 : Math.min(Math.max(Number(delayMs) || 0, 0), MAX_FINISH_DELAY_MS);

    window.setTimeout(() => {
      regions.forEach((region) => {
        region.classList.remove('tb-skeleton-active');
        region.setAttribute('aria-busy', 'false');
        const status = region.querySelector(':scope > .tb-skeleton-status');
        if (status) status.textContent = '';
        const view = region.querySelector(':scope > .tb-skeleton-view');
        if (view) view.remove();
      });
    }, delay);
  }

  window.Trashbolt.finishLoading = finishLoading;
  showSkeletons();

  // Clear placeholders if a page script does not finish.
  window.setTimeout(() => finishLoading('*', 0), SAFETY_RELEASE_MS);
})();
