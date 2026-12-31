import {
  clearErrorOnInput,
  isValidEmail,
  nationalPhoneDigits,
  setFieldError,
  setSubmitting,
  syncAuthViewport,
} from "./auth-form.mjs";

const form = document.getElementById("signup-form");
const fields = {
  name: {
    input: document.getElementById("full-name"),
    error: document.getElementById("full-name-error"),
  },
  email: {
    input: document.getElementById("email-address"),
    error: document.getElementById("email-address-error"),
  },
  phone: {
    input: document.getElementById("phone-number"),
    error: document.getElementById("phone-number-error"),
  },
};

Object.values(fields).forEach(({ input, error }) => clearErrorOnInput(input, error));
syncAuthViewport();

fields.phone.input.addEventListener("input", () => {
  fields.phone.input.value = fields.phone.input.value.replace(/[^\d\s]/g, "");
});

form.addEventListener("submit", (event) => {
  const name = fields.name.input.value.trim();
  const email = fields.email.input.value.trim();
  const phone = nationalPhoneDigits(fields.phone.input.value);
  const problems = {
    name: name.length < 2 ? "Please enter your full name." : "",
    email: isValidEmail(email) ? "" : "Please enter a valid email address.",
    phone: phone ? "" : "Please enter a valid Nigerian phone number.",
  };

  Object.entries(problems).forEach(([field, message]) => {
    setFieldError(fields[field].input, fields[field].error, message);
  });
  if (Object.values(problems).some(Boolean)) {
    event.preventDefault();
    return;
  }

  setSubmitting(
    document.getElementById("signup-submit"),
    document.getElementById("signup-spinner"),
    document.getElementById("signup-btn-text"),
    "Creating account...",
  );
});
