import { setSubmitting, syncAuthViewport } from "./auth-form.mjs";

const CODE_LENGTH = 6;
const digitInputs = Array.from(document.querySelectorAll(".otp-digit"));
const form = document.getElementById("otp-form");
const errorElement = document.getElementById("otp-error");
const resendButton = document.getElementById("resend-btn");
const resendCountdown = document.getElementById("resend-countdown");
const expiryElement = document.getElementById("otp-expiry");
const expiryCountdown = document.getElementById("otp-expiry-countdown");
const submitButton = document.getElementById("otp-submit");

syncAuthViewport();

function formatCountdown(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

function startCountdown(element, initialSeconds, onComplete) {
  if (!element) {
    onComplete();
    return;
  }

  let remainingSeconds = Math.max(0, initialSeconds);

  if (remainingSeconds <= 0) {
    onComplete();
    return;
  }

  const update = () => {
    element.textContent = formatCountdown(remainingSeconds);
    if (remainingSeconds <= 0) {
      window.clearInterval(timer);
      onComplete();
      return;
    }
    remainingSeconds -= 1;
  };

  const timer = window.setInterval(update, 1000);
  update();
}

if (resendButton) {
  const resendSeconds = Number.parseInt(resendButton.dataset.resendSeconds || "0", 10);
  startCountdown(
    resendCountdown,
    resendSeconds,
    () => {
      resendButton.disabled = false;
      const resendText = document.getElementById("resend-text");
      if (resendText) resendText.textContent = "Resend Code";
    },
  );
}

if (expiryElement) {
  const expirySeconds = Number.parseInt(expiryElement.dataset.expirySeconds || "0", 10);
  startCountdown(
    expiryCountdown,
    expirySeconds,
    () => {
      expiryElement.textContent = "The verification code has expired. Request a new code.";
      if (submitButton) submitButton.disabled = true;
    },
  );
}

function clearError() {
  errorElement.textContent = "";
  errorElement.classList.add("hidden");
  digitInputs.forEach((input) => input.removeAttribute("aria-invalid"));
}

function showError(message) {
  errorElement.textContent = message;
  errorElement.classList.remove("hidden");
  digitInputs.forEach((input) => input.setAttribute("aria-invalid", "true"));
}

digitInputs.forEach((input, index) => {
  input.addEventListener("input", (event) => {
    const digits = event.target.value.replace(/\D/g, "");
    if (digits.length > 1) {
      digits.split("").slice(0, CODE_LENGTH).forEach((digit, offset) => {
        if (digitInputs[index + offset]) digitInputs[index + offset].value = digit;
      });
      digitInputs[Math.min(index + digits.length, digitInputs.length - 1)].focus();
    } else {
      event.target.value = digits;
      if (digits && index < digitInputs.length - 1) digitInputs[index + 1].focus();
    }
    clearError();
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "Backspace" && !input.value && index > 0) {
      digitInputs[index - 1].focus();
      digitInputs[index - 1].value = "";
    }
  });

  input.addEventListener("paste", (event) => {
    event.preventDefault();
    const pasted = event.clipboardData.getData("text").replace(/\D/g, "").slice(0, CODE_LENGTH);
    if (!pasted) return;
    pasted.split("").forEach((digit, position) => {
      if (digitInputs[position]) digitInputs[position].value = digit;
    });
    digitInputs[Math.min(pasted.length, digitInputs.length) - 1].focus();
    clearError();
  });
});

form.addEventListener("submit", (event) => {
  const code = digitInputs.map((input) => input.value).join("");
  if (!new RegExp(`^\\d{${CODE_LENGTH}}$`).test(code)) {
    event.preventDefault();
    showError("Please enter the complete six-digit verification code.");
    digitInputs.find((input) => !input.value)?.focus();
    return;
  }

  clearError();
  setSubmitting(
    document.getElementById("otp-submit"),
    document.getElementById("otp-spinner"),
    document.getElementById("otp-btn-text"),
    "Verifying...",
  );
});
