(function() {
    function getFilterCollapseElements() {
        return Array.from(document.querySelectorAll('[id$="-filter-collapse"], #filter-collapse'));
    }

    function isFilterOpen() {
        return getFilterCollapseElements().some(function(el) {
            if (!el) {
                return false;
            }
            if (el.classList.contains('show')) {
                return true;
            }
            var ariaExpanded = el.getAttribute('aria-expanded');
            return ariaExpanded === 'true';
        });
    }

    function updateIcon(isOpen) {
        var slider = document.getElementById('appbar-filter-icon-sliders');
        var times = document.getElementById('appbar-filter-icon-times');
        var button = document.getElementById('appbar-filter-toggle-btn');
        if (!slider || !times || !button) {
            return;
        }

        if (isOpen) {
            slider.style.opacity = '0';
            slider.style.transform = 'translate(-50%, -50%) rotate(-15deg) scale(0.8)';
            times.style.opacity = '1';
            times.style.transform = 'translate(-50%, -50%) rotate(0deg) scale(1)';
            button.title = 'Close Filters';
        } else {
            slider.style.opacity = '1';
            slider.style.transform = 'translate(-50%, -50%) rotate(0deg) scale(1)';
            times.style.opacity = '0';
            times.style.transform = 'translate(-50%, -50%) rotate(90deg) scale(0.8)';
            button.title = 'Open Filters';
        }
    }

    function refresh() {
        updateIcon(isFilterOpen());
    }

    function createObserver() {
        var observer = new MutationObserver(function() {
            refresh();
        });
        var targets = getFilterCollapseElements();
        if (targets.length) {
            targets.forEach(function(target) {
                observer.observe(target, { attributes: true, attributeFilter: ['class', 'aria-expanded', 'style'] });
            });
        }
        observer.observe(document.body, { childList: true, subtree: true });
        return observer;
    }

    function start() {
        refresh();
        createObserver();
        setInterval(refresh, 500);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start);
    } else {
        start();
    }
})();
