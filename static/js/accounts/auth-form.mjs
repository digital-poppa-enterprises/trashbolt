const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const FIELD_OK_CLASSES = ["border-outline", "focus:border-primary", "focus:ring-primary/20"];
const FIELD_ERROR_CLASSES = ["border-error", "focus:border-error", "focus:ring-error/20"];

export function isValidEmail(value) {
  return EMAIL_PATTERN.test(value.trim());
}

export function nationalPhoneDigits(value) {
  const digits = String(value).replace(/\D/g, "");
  const nationalDigits = digits.length === 11 && digits.startsWith("0") ? digits.slice(1) : digits;
  return nationalDigits.length === 10 ? nationalDigits : null;
}

export function setFieldError(input, errorElement, message) {
  errorElement.textContent = message || "";
  errorElement.classList.toggle("hidden", !message);
  FIELD_OK_CLASSES.forEach((name) => input.classList.toggle(name, !message));
  FIELD_ERROR_CLASSES.forEach((name) => input.classList.toggle(name, Boolean(message)));
  if (message) input.setAttribute("aria-invalid", "true");
  else input.removeAttribute("aria-invalid");
}

export function clearErrorOnInput(input, errorElement) {
  input.addEventListener("input", () => {
    if (!errorElement.classList.contains("hidden")) setFieldError(input, errorElement, "");
  });
}

export function setSubmitting(button, spinner, label, submittingText) {
  button.disabled = true;
  spinner.classList.remove("hidden");
  label.textContent = submittingText;
}

export function syncAuthViewport() {
  if (!window.visualViewport) return;

  const sync = () => {
    const height = Math.round(window.visualViewport.height);
    document.documentElement.style.setProperty("--tb-visual-height", `${height}px`);
    document.body.classList.toggle(
      "tb-viewport-reduced",
      height < window.innerHeight - 120,
    );
  };

  sync();
  window.visualViewport.addEventListener("resize", sync);
  window.addEventListener("resize", sync);
}
