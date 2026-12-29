(() => {
  "use strict";

  // Die Gipfelseite kommt fertig aus scripts/build.py; hier wird nur die Galerie bedienbar.
  const slideshow = document.querySelector("[data-slideshow]");
  if (!slideshow) return;

  const image = slideshow.querySelector("img");
  const images = slideshow.dataset.images.split(" ");
  const summitName = slideshow.dataset.name;
  const previous = document.createElement("button");
  const next = document.createElement("button");
  const counter = document.createElement("span");
  let activeIndex = 0;

  image.addEventListener("error", () => {
    image.alt = `Bild nicht verfügbar: ${summitName}`;
  });

  previous.className = "slide-arrow slide-previous";
  previous.type = "button";
  previous.setAttribute("aria-label", "Vorheriges Bild");
  previous.textContent = "‹";

  next.className = "slide-arrow slide-next";
  next.type = "button";
  next.setAttribute("aria-label", "Nächstes Bild");
  next.textContent = "›";

  counter.className = "slide-counter";

  function showImage(index) {
    activeIndex = (index + images.length) % images.length;
    image.src = images[activeIndex];
    image.alt = `Ansicht ${activeIndex + 1} von ${images.length}: ${summitName}`;
    counter.textContent = `${activeIndex + 1} / ${images.length}`;
  }

  previous.addEventListener("click", () => showImage(activeIndex - 1));
  next.addEventListener("click", () => showImage(activeIndex + 1));
  slideshow.append(previous, next, counter);
  showImage(0);
})();
