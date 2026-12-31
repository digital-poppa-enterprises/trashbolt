/**
 * Trashbolt core — shared foundation, loaded first on every page.
 *
 * Creates the `window.Trashbolt` namespace and provides the helpers that more
 * than one page needs:
 *
 *   Trashbolt.keys       Registry of every browser-storage key (see below).
 *   Trashbolt.store      Safe, JSON-based wrappers around sessionStorage / localStorage.
 *   Trashbolt.services   The three collection services (single source of truth).
 *   Trashbolt.dom        Tiny DOM helpers (byId, setVisible, escapeHtml).
 *   Trashbolt.forms      Shared validation and form-state helpers.
 *   Trashbolt.localDate  Today's date as YYYY-MM-DD in the visitor's timezone.
 *
 * PROTOTYPE NOTE: Helpers in this file do not talk to a server; browser storage
 * is used by prototype screens. MyTrashbolt and the Collection Details booking
 * form use Django-backed account and saved-address data instead.
 */
(function () {
  'use strict';

  const Trashbolt = (window.Trashbolt = window.Trashbolt || {});

  /* ------------------------------------------------------------------------
   * Browser storage
   *
   * Every key the prototype writes is listed here, with the shape of its value.
   * Values are stored as JSON. Keys are prefixed `tb_` to avoid collisions.
   *
   * sessionStorage (cleared when the tab is closed)
   *   STARTUP_SEEN        true once the startup splash has been shown in this tab.
   *   AUTH_PENDING        { mode: 'signup' | 'signin', email, name?, phone? }
   *                       Written by prototype Sign Up / Sign In and read by OTP/Home.
   *   PROFILE             Legacy prototype profile data; not used by MyTrashbolt.
   *   SELECTED_SERVICE    'instant' | 'scheduled' | 'monthly' — last service chosen
   *                       on Services; restores the choice when Collection Details
   *                       is reopened without a ?service= parameter.
   *   BOOKING_DRAFT       { serviceKey, serviceName, address, instructions, date, time }
   *                       Unsent draft from the prototype flow; the real Collection
   *                       Details form submits a Django booking instead.
   *   CANCELLED_REFS      ['TB-000123', …] sample bookings the visitor "cancelled".
   *   RESCHEDULED         { 'TB-000123': { date, time } } preferred times saved from
   *                       the Reschedule dialog. Preferences only; nothing is booked.
   *   READ_NOTIFICATIONS  ['booking-received', …] ids of notifications marked read.
   *
   * localStorage (persists between visits)
   *   ADDRESSES           Legacy prototype addresses; MyTrashbolt and the real booking
   *                       form use user-scoped Django SavedAddress records.
   * ---------------------------------------------------------------------- */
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

  /**
   * Builds a JSON store around one Web Storage area. The area is looked up on
   * every call because merely touching `window.localStorage` can throw when a
   * browser blocks storage (private modes, strict cookie settings). Every
   * failure degrades to the fallback value — the prototype keeps working, it
   * just cannot remember anything.
   */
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

  /* ------------------------------------------------------------------------
   * Services
   * ---------------------------------------------------------------------- */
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

  /* ------------------------------------------------------------------------
   * DOM helpers
   * ---------------------------------------------------------------------- */
  const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

  Trashbolt.dom = Object.freeze({
    byId: (id) => document.getElementById(id),

    /** Shows or hides an element with the shared `hidden` utility class. */
    setVisible(element, visible) {
      if (element) element.classList.toggle('hidden', !visible);
    },

    /** Escapes text before it is placed into an innerHTML template. */
    escapeHtml: (value) => String(value).replace(/[&<>"']/g, (character) => ESCAPES[character])
  });

  /* ------------------------------------------------------------------------
   * Dates
   * ---------------------------------------------------------------------- */

  /** Today as YYYY-MM-DD in the visitor's local timezone (not UTC). */
  Trashbolt.localDate = function localDate(date = new Date()) {
    const offsetMs = date.getTimezoneOffset() * 60000;
    return new Date(date.getTime() - offsetMs).toISOString().slice(0, 10);
  };

  /* ------------------------------------------------------------------------
   * Forms
   * ---------------------------------------------------------------------- */
  const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

  /** Classes swapped on a text field when it enters or leaves the error state. */
  const FIELD_OK_CLASSES = ['border-outline', 'focus:border-primary', 'focus:ring-primary/20'];
  const FIELD_ERROR_CLASSES = ['border-error', 'focus:border-error', 'focus:ring-error/20'];

  const isValidEmail = (value) => EMAIL_PATTERN.test(value);

  /**
   * Converts what the visitor typed into the national part of a Nigerian
   * mobile number (10 digits, no leading zero), or returns null if invalid.
   * The Sign Up screen shows a fixed "+234" prefix, so "0801 234 5678" and
   * "801 234 5678" both become "8012345678".
   */
  function nationalPhoneDigits(value) {
    const digits = String(value).replace(/\D/g, '').replace(/^0/, '');
    return digits.length === 10 ? digits : null;
  }

  /** Applies or clears the error styling and accessibility state of a field. */
  function markInvalid(input, invalid) {
    if (!input) return;
    FIELD_OK_CLASSES.forEach((name) => input.classList.toggle(name, !invalid));
    FIELD_ERROR_CLASSES.forEach((name) => input.classList.toggle(name, invalid));
    if (invalid) input.setAttribute('aria-invalid', 'true');
    else input.removeAttribute('aria-invalid');
  }

  /** Shows (message) or clears (empty message) a field's inline error. */
  function setFieldError(input, errorElement, message) {
    if (!input || !errorElement) return;
    errorElement.textContent = message || '';
    errorElement.classList.toggle('hidden', !message);
    markInvalid(input, Boolean(message));
  }

  /** Clears a field's error the first time the visitor edits it again. */
  function clearErrorOnInput(input, errorElement) {
    input.addEventListener('input', () => {
      if (!errorElement.classList.contains('hidden')) setFieldError(input, errorElement, '');
    });
  }

  /** Puts a submit button into its "working" state (disabled, spinner, new label). */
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
