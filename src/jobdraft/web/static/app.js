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
    const label = button.innerHTML;
    try {
      await navigator.clipboard.writeText(field.value);
      button.textContent = "Copied";
    } catch {
      field.select();
      button.textContent = "Press Ctrl+C";
    }
    setTimeout(() => { button.innerHTML = label; }, 2000);
  });
});

// A screenshot can be chosen, dropped on the box, or pasted with Ctrl+V.
const shot = document.querySelector('input[name="screenshot"]');
if (shot) {
  const drop = document.querySelector(".drop");
  const name = document.getElementById("drop-file");
  const show = () => {
    const chosen = shot.files.length > 0;
    if (name) name.textContent = chosen ? shot.files[0].name : "";
    if (drop) drop.classList.toggle("has-file", chosen);
  };
  const take = (file) => {
    if (!file || !file.type.startsWith("image/")) return false;
    const holder = new DataTransfer();
    holder.items.add(file);
    shot.files = holder.files;
    show();
    return true;
  };
  shot.addEventListener("change", show);
  document.addEventListener("paste", (event) => {
    const image = [...(event.clipboardData?.files ?? [])].find((f) => f.type.startsWith("image/"));
    if (take(image)) event.preventDefault();
  });
  if (drop) {
    ["dragenter", "dragover"].forEach((type) => drop.addEventListener(type, (event) => {
      event.preventDefault();
      drop.classList.add("over");
    }));
    ["dragleave", "drop"].forEach((type) => drop.addEventListener(type, (event) => {
      event.preventDefault();
      drop.classList.remove("over");
    }));
    drop.addEventListener("drop", (event) => { take([...event.dataTransfer.files][0]); });
  }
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

// Settings: show one section at a time. The links also work as plain page links
// (?tab=...), so this only makes switching instant.
const panes = [...document.querySelectorAll(".pane")];
if (panes.length) {
  const links = [...document.querySelectorAll(".steps a[data-tab]")];
  // Slide the tab strip sideways so the chosen tab is visible, without moving the page up or down.
  const centre = (link) => {
    const strip = link && link.closest(".stepper");
    if (strip) strip.scrollLeft = link.offsetLeft - (strip.clientWidth - link.offsetWidth) / 2;
  };
  const show = (key, push) => {
    if (!panes.some((p) => p.id === key)) return false;
    panes.forEach((p) => p.classList.toggle("active", p.id === key));
    links.forEach((a) => {
      if (a.dataset.tab === key) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    centre(links.find((a) => a.dataset.tab === key));
    if (push) {
      const url = new URL(window.location.href);
      url.searchParams.set("tab", key);
      url.searchParams.delete("done");
      url.hash = "";
      window.history.replaceState(null, "", url);
      if (window.matchMedia("(max-width: 900px)").matches) window.scrollTo({ top: 0 });
    }
    return true;
  };
  document.querySelectorAll("a[data-tab]").forEach((a) => {
    a.addEventListener("click", (event) => {
      if (show(a.dataset.tab, true)) event.preventDefault();
    });
  });
  const wanted = window.location.hash.slice(1);
  if (wanted && !new URL(window.location.href).searchParams.get("tab")) show(wanted, false);
  centre(links.find((a) => a.getAttribute("aria-current")));
}
