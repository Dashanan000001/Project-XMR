"use strict";
document.querySelector("#login").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const error = document.querySelector("#error");
  form.querySelector("button").disabled = true;
  error.textContent = "";
  try {
    const response = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Project-XMR": "1" },
      body: JSON.stringify({ password: form.password.value }),
    });
    form.reset();
    if (response.ok) location.replace("/");
    else error.textContent = (await response.json()).detail || "Sign-in failed";
  } catch {
    error.textContent = "Cannot reach the dashboard.";
  } finally {
    form.querySelector("button").disabled = false;
  }
});
