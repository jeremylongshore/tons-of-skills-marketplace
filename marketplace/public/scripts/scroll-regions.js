// A code block or table wider than the screen scrolls sideways. A region that scrolls must be
// reachable from the keyboard (WCAG 2.1.1), so each one that has no focusable content of its own
// becomes a tab stop. Blocks highlighted at build time already carry tabindex; this covers the rest.
(function () {
  var regions = document.querySelectorAll('pre:not([tabindex]), .table-wrap:not([tabindex])');
  for (var i = 0; i < regions.length; i += 1) {
    regions[i].setAttribute('tabindex', '0');
  }
})();
