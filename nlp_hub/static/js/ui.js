// Shared behaviour on every page: theme, mobile menu, toasts and small helpers.
(function () {
  "use strict";
  const root = document.documentElement;

  /* Theme */
  const themeToggle = document.getElementById("theme-toggle");
  const syncThemeToggle = () =>
    themeToggle.setAttribute("aria-pressed", String(root.dataset.theme === "dark"));
  themeToggle.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("theme", root.dataset.theme); } catch (e) { /* not remembered */ }
    syncThemeToggle();
  });
  syncThemeToggle();

  /* Mobile menu */
  const navToggle = document.getElementById("nav-toggle");
  const menu = document.getElementById("nav-menu");
  const setMenu = (open) => {
    menu.classList.toggle("is-open", open);
    navToggle.setAttribute("aria-expanded", String(open));
  };
  navToggle.addEventListener("click", () => setMenu(!menu.classList.contains("is-open")));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && menu.classList.contains("is-open")) {
      setMenu(false);
      navToggle.focus();
    }
  });

  /* Toasts */
  const toasts = document.getElementById("toasts");

  function arm(toast) {
    toast.querySelector(".toast__close").addEventListener("click", () => toast.remove());
    // Errors stay until dismissed; other messages leave on their own.
    if (!toast.classList.contains("toast--error")) setTimeout(() => toast.remove(), 6000);
  }

  function showToast(message, type = "info", link = null) {
    const toast = document.createElement("div");
    toast.className = `toast toast--${type}`;
    toast.setAttribute("role", type === "error" ? "alert" : "status");
    const text = document.createElement("p");
    text.textContent = message;
    if (link) {
      const anchor = document.createElement("a");
      anchor.href = link.href;
      anchor.textContent = link.label;
      text.append(" ", anchor);
    }
    const close = document.createElement("button");
    close.type = "button";
    close.className = "toast__close";
    close.setAttribute("aria-label", "Dismiss message");
    close.textContent = "×";
    toast.append(text, close);
    // Keep at most three, so repeated errors cannot cover the page.
    while (toasts.children.length >= 3) toasts.firstElementChild.remove();
    toasts.append(toast);
    arm(toast);
  }

  toasts.querySelectorAll(".toast").forEach(arm);

  /* Ask before destructive form submissions */
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  /* Show saved times in the visitor's own time zone */
  const format = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
  document.querySelectorAll("time[datetime]").forEach((node) => {
    const date = new Date(node.getAttribute("datetime"));
    if (!Number.isNaN(date.getTime())) node.textContent = format.format(date);
  });

  window.NLPHub = { showToast };
})();
