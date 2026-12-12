(() => {
  "use strict";

  const weeklyLinks = document.querySelectorAll("[data-weekly-summit]");
  const summits = window.BahnbergeData?.summits;
  if (weeklyLinks.length === 0 || !Array.isArray(summits) || summits.length === 0) return;

  const today = new Date();
  const currentMonday = new Date(Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()));
  const daysSinceMonday = (currentMonday.getUTCDay() + 6) % 7;
  currentMonday.setUTCDate(currentMonday.getUTCDate() - daysSinceMonday);
  const weekIndex = Math.floor(currentMonday.getTime() / 604800000);
  const summit = summits[weekIndex % summits.length];

  weeklyLinks.forEach(link => {
    link.href = summit.page;
    link.setAttribute("aria-label", `Tour der Woche: ${summit.name}`);
  });
})();
