/** Shared browser utilities for Trashbolt pages. */
(function () {
  'use strict';

  const Trashbolt = (window.Trashbolt = window.Trashbolt || {});

  // Shared browser storage keys used by prototype pages.
  Trashbolt.keys = Object.freeze({
    STARTUP_SEEN: 'tb_startup_seen',
    AUTH_PENDING: 'tb_auth_pending',
    PROFILE: 'tb_profile',
    SELECTED_SERVICE: 'tb_selected_service',
    BOOKING_DRAFT: 'tb_booking_draft',
    CANCELLED_REFS: 'tb_cancelled_refs',
    RESCHEDULED: 'tb_rescheduled',
    READ_NOTIFICATIONS: 'tb_notifications_read',
    ADDRESSES: 'tb_addresses',
    SUPPORT_POSITION: 'tb_support_position'
  });

  // Look up storage on each call because browsers may block access to it.
  function createStore(getArea) {
    return {
      get(key, fallback = null) {
        try {
          const raw = getArea().getItem(key);
          return raw === null ? fallback : JSON.parse(raw);
        } catch (_) {
          return fallback;
        }
      },
      set(key, value) {
        try {
          getArea().setItem(key, JSON.stringify(value));
          return true;
        } catch (_) {
          return false;
        }
      },
      remove(key) {
        try {
          getArea().removeItem(key);
          return true;
        } catch (_) {
          return false;
        }
      }
    };
  }

  Trashbolt.store = Object.freeze({
    session: createStore(() => window.sessionStorage),
    local: createStore(() => window.localStorage)
  });

  // Available collection services.
  const SERVICES_BY_KEY = Object.freeze({
    instant: Object.freeze({ key: 'instant', name: 'Instant Pickup', icon: 'bi-lightning-charge' }),
    scheduled: Object.freeze({ key: 'scheduled', name: 'Scheduled Pickup', icon: 'bi-calendar2-week' }),
    monthly: Object.freeze({ key: 'monthly', name: 'Monthly Collection', icon: 'bi-arrow-repeat' })
  });

  Trashbolt.services = Object.freeze({
    defaultKey: 'instant',
    byKey: SERVICES_BY_KEY,
    isKey: (value) => typeof value === 'string' && Object.prototype.hasOwnProperty.call(SERVICES_BY_KEY, value)
  });

  // DOM helpers.
  const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

  Trashbolt.dom = Object.freeze({
    byId: (id) => document.getElementById(id),

    /** Toggle the shared `hidden` class. */
    setVisible(element, visible) {
      if (element) element.classList.toggle('hidden', !visible);
    },

    /** Escape text before adding it to HTML. */
    escapeHtml: (value) => String(value).replace(/[&<>"']/g, (character) => ESCAPES[character])
  });

  // Local date helper.

  /** Return today's date in the visitor's timezone. */
  Trashbolt.localDate = function localDate(date = new Date()) {
    const offsetMs = date.getTimezoneOffset() * 60000;
    return new Date(date.getTime() - offsetMs).toISOString().slice(0, 10);
  };

  // Form helpers.
  const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

  /** Classes used for valid and invalid fields. */
  const FIELD_OK_CLASSES = ['border-outline', 'focus:border-primary', 'focus:ring-primary/20'];
  const FIELD_ERROR_CLASSES = ['border-error', 'focus:border-error', 'focus:ring-error/20'];

  const isValidEmail = (value) => EMAIL_PATTERN.test(value);

  /** Return 10 Nigerian mobile digits without a leading zero, or null if invalid. */
  function nationalPhoneDigits(value) {
    const digits = String(value).replace(/\D/g, '').replace(/^0/, '');
    return digits.length === 10 ? digits : null;
  }

  /** Update a field's error styling and accessibility state. */
  function markInvalid(input, invalid) {
    if (!input) return;
    FIELD_OK_CLASSES.forEach((name) => input.classList.toggle(name, !invalid));
    FIELD_ERROR_CLASSES.forEach((name) => input.classList.toggle(name, invalid));
    if (invalid) input.setAttribute('aria-invalid', 'true');
    else input.removeAttribute('aria-invalid');
  }

  /** Show or clear a field's inline error. */
  function setFieldError(input, errorElement, message) {
    if (!input || !errorElement) return;
    errorElement.textContent = message || '';
    errorElement.classList.toggle('hidden', !message);
    markInvalid(input, Boolean(message));
  }

  /** Clear a field's error when the user edits it. */
  function clearErrorOnInput(input, errorElement) {
    input.addEventListener('input', () => {
      if (!errorElement.classList.contains('hidden')) setFieldError(input, errorElement, '');
    });
  }

  /** Show the submit button's working state. */
  function setSubmitting(button, spinner, labelElement, label) {
    button.disabled = true;
    spinner.classList.remove('hidden');
    labelElement.textContent = label;
  }

  Trashbolt.forms = Object.freeze({
    isValidEmail,
    nationalPhoneDigits,
    markInvalid,
    setFieldError,
    clearErrorOnInput,
    setSubmitting
  });
})();
