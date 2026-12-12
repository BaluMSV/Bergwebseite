(() => {
  "use strict";

  const menu = document.querySelector(".home-menu");
  const toggle = menu.querySelector("summary");

  document.addEventListener("click", event => {
    if (!menu.contains(event.target)) menu.open = false;
  });

  menu.addEventListener("keydown", event => {
    if (event.key === "Escape" && menu.open) {
      menu.open = false;
      toggle.focus();
    }
  });
})();
