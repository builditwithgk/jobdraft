"use strict";

// Show that a slow request is running, and stop a second click.
document.addEventListener("submit", (event) => {
  const form = event.target;
  if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
    event.preventDefault();
    return;
  }
  if (!form.dataset.busy) return;
  const note = document.createElement("p");
  note.className = "busy";
  note.setAttribute("role", "status");
  note.textContent = form.dataset.busy;
  form.appendChild(note);
  // Disable after the browser has collected the clicked button's value.
  setTimeout(() => form.querySelectorAll("button").forEach((b) => { b.disabled = true; }), 0);
});

// Coming back with the Back button must not leave buttons disabled.
window.addEventListener("pageshow", (event) => { if (event.persisted) window.location.reload(); });

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const field = document.getElementById(button.dataset.copy);
    const label = button.textContent;
    try {
      await navigator.clipboard.writeText(field.value);
      button.textContent = "Copied";
    } catch {
      field.select();
      button.textContent = "Press Ctrl+C";
    }
    setTimeout(() => { button.textContent = label; }, 2000);
  });
});

// Ctrl+V of a screenshot goes into the file field.
const shot = document.querySelector('input[name="screenshot"]');
if (shot) {
  document.addEventListener("paste", (event) => {
    const image = [...(event.clipboardData?.files ?? [])].find((f) => f.type.startsWith("image/"));
    if (!image) return;
    const holder = new DataTransfer();
    holder.items.add(image);
    shot.files = holder.files;
    event.preventDefault();
  });
}

// Changing provider clears values that belonged to the previous one.
const preset = document.getElementById("preset");
if (preset) {
  preset.addEventListener("change", () => {
    const option = preset.selectedOptions[0];
    const model = document.getElementById("model-name");
    const url = document.getElementById("base-url");
    model.value = "";
    url.value = "";
    model.placeholder = option.dataset.model || "Required";
    url.placeholder = option.dataset.url || "Required, ending in /v1";
    const help = document.getElementById("preset-help");
    const link = document.getElementById("guide-link");
    help.textContent = option.dataset.help + " ";
    link.href = link.href.split("#")[0] + "#" + option.dataset.guide;
    help.appendChild(link);
  });
}
