import {
  clearErrorOnInput,
  isValidEmail,
  setFieldError,
  setSubmitting,
  syncAuthViewport,
} from "./auth-form.mjs";

const form = document.getElementById("signin-form");
const emailInput = document.getElementById("signin-email");
const emailError = document.getElementById("signin-email-error");

clearErrorOnInput(emailInput, emailError);
syncAuthViewport();

form.addEventListener("submit", (event) => {
  const email = emailInput.value.trim();
  if (!isValidEmail(email)) {
    event.preventDefault();
    setFieldError(emailInput, emailError, "Please enter a valid email address.");
    return;
  }

  setFieldError(emailInput, emailError, "");
  setSubmitting(
    document.getElementById("signin-submit"),
    document.getElementById("signin-spinner"),
    document.getElementById("signin-btn-text"),
    "Sending code...",
  );
});
