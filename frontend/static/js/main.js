// main.js — Shared UI behaviors (dismissible flash alerts)

document.addEventListener("DOMContentLoaded", () => {
  const closeButtons = document.querySelectorAll(".alert-close");
  closeButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const alertBox = btn.closest(".alert");
      if (alertBox) {
        alertBox.remove();
      }
    });
  });
});
