// Collapses the footer site map into one tappable row per group on phones,
// so it no longer fills the whole screen (owner screenshot, 2026-12-11).
// Progressive enhancement: without this script every link stays visible, and
// at tablet and desktop widths the groups are plain columns with no buttons.
(function () {
    var columns = document.querySelectorAll('footer .footer-col');
    if (!columns.length || !window.matchMedia) return;
    var phone = window.matchMedia('(max-width: 768px)');
    var groups = [];

    columns.forEach(function (col, index) {
        var heading = col.querySelector('.footer-heading');
        var panel = col.querySelector('ul');
        if (!heading || !panel) return;
        var label = heading.textContent.trim();
        var panelId = panel.id || 'footer-group-' + index;
        panel.id = panelId;
        groups.push({ col: col, heading: heading, panel: panel, label: label, panelId: panelId });
    });

    function collapse(group) {
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'footer-toggle';
        button.setAttribute('aria-expanded', 'false');
        button.setAttribute('aria-controls', group.panelId);
        button.innerHTML = '<span></span><svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"></polyline></svg>';
        button.firstChild.textContent = group.label;
        button.addEventListener('click', function () {
            var open = button.getAttribute('aria-expanded') === 'true';
            button.setAttribute('aria-expanded', String(!open));
            group.col.classList.toggle('is-open', !open);
        });
        group.heading.textContent = '';
        group.heading.appendChild(button);
        group.col.classList.add('is-collapsible');
        group.col.classList.remove('is-open');
    }

    function expand(group) {
        group.heading.textContent = group.label;
        group.col.classList.remove('is-collapsible', 'is-open');
    }

    function apply() {
        groups.forEach(phone.matches ? collapse : expand);
    }

    apply();
    if (phone.addEventListener) phone.addEventListener('change', apply);
})();
