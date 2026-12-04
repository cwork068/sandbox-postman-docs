/* PARCELPOINT GO docs: animations only.
 * Fade-and-rise on scroll for landing-page sections (elements with .pp-reveal).
 * API reference pages have no .pp-reveal elements, so they stay static and fast.
 * Does nothing when the visitor prefers reduced motion. */
(function () {
  "use strict";

  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce) return;

  document.documentElement.classList.add("pp-js");

  var observer = null;
  if ("IntersectionObserver" in window) {
    observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("pp-in");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -8% 0px" }
    );
  }

  function scan() {
    var nodes = document.querySelectorAll(".pp-reveal:not([data-pp-seen])");
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      el.setAttribute("data-pp-seen", "1");
      if (observer) observer.observe(el);
      else el.classList.add("pp-in");
    }
  }

  // The docs site navigates client-side, so re-scan when the DOM changes.
  var queued = false;
  function schedule() {
    if (queued) return;
    queued = true;
    window.requestAnimationFrame(function () {
      queued = false;
      scan();
    });
  }

  scan();
  new MutationObserver(schedule).observe(document.documentElement, { childList: true, subtree: true });
})();
