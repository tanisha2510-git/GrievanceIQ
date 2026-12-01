// complaint.js — Client-side validation & character counter on the submission form

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("complaint-form");
  const descInput = document.getElementById("description");
  const counter = document.getElementById("desc-counter");

  if (descInput && counter) {
    const updateCounter = () => {
      counter.textContent = `${descInput.value.length} / 3000`;
    };
    updateCounter();
    descInput.addEventListener("input", updateCounter);
  }

  if (form) {
    form.addEventListener("submit", (event) => {
      const title = (document.getElementById("title")?.value || "").trim();
      const category = (document.getElementById("category")?.value || "").trim();
      const department = (document.getElementById("department")?.value || "").trim();
      const description = (descInput?.value || "").trim();

      if (title.length < 5 || !category || department.length < 2 || description.length < 15) {
        // Allow server validation fallback if desired, or flag invalid fields cleanly
        [
          { id: "title", ok: title.length >= 5 },
          { id: "category", ok: Boolean(category) },
          { id: "department", ok: department.length >= 2 },
          { id: "description", ok: description.length >= 15 },
        ].forEach(({ id, ok }) => {
          const el = document.getElementById(id);
          if (el) {
            el.classList.toggle("is-invalid", !ok);
          }
        });
      }
    });
  }
});
