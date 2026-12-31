/**
 * Services (app/services.html): the three collection services.
 *
 * A ?service= parameter highlights the corresponding service card.
 */
(function () {
  'use strict';

  const { finishLoading } = window.Trashbolt;

  const highlighted = new URLSearchParams(window.location.search).get('service');
  if (highlighted) {
    document.querySelectorAll('[data-service-card]').forEach((card) => {
      const selected = card.getAttribute('data-service-card') === highlighted;
      card.classList.toggle('ring-2', selected);
      card.classList.toggle('ring-primary', selected);
      const badge = card.querySelector('[data-selected-badge]');
      if (badge) badge.classList.toggle('hidden', !selected);
    });
  }

  finishLoading('services', 150);
})();
