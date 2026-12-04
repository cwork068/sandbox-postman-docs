/* PARCELPOINT GO docs: animations only.
 *
 * Browsers that support CSS scroll-driven animations (animation-timeline: view())
 * animate the landing page with CSS alone, so this script does nothing there.
 * Other browsers (for example Firefox) get the same fade-and-rise through an
 * IntersectionObserver. Elements stay visible unless this script marks them, so
 * a late or missing script never hides content. API reference pages have no
 * .pp-reveal elements and stay static. Does nothing for reduced motion. */
(function () {
  "use strict";

  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  if (window.CSS && CSS.supports && CSS.supports("animation-timeline: view()")) return;
  if (!("IntersectionObserver" in window)) return;

  var observer = new IntersectionObserver(
    function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.setAttribute("data-pp", "in");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.12, rootMargin: "0px 0px -8% 0px" }
  );

  function scan() {
    var nodes = document.querySelectorAll(".pp-reveal:not([data-pp])");
    for (var i = 0; i < nodes.length; i++) {
      nodes[i].setAttribute("data-pp", "hidden");
      observer.observe(nodes[i]);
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
