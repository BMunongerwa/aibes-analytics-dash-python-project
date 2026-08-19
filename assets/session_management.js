(function() {
    var SESSION_TIMEOUT_MS = 20 * 60 * 1000; // 20 minutes
    var inactivityTimer = null;
    var internalNavigation = false;

    function sendLogoutBeacon() {
        try {
            if (navigator.sendBeacon) {
                navigator.sendBeacon('/apps/logout-beacon');
            } else {
                fetch('/apps/logout-beacon', {
                    method: 'POST',
                    credentials: 'same-origin',
                    keepalive: true
                });
            }
        } catch (err) {
            console.warn('Logout beacon error:', err);
        }
    }

    function logoutAfterInactivity() {
        fetch('/apps/logout-beacon', {
            method: 'POST',
            credentials: 'same-origin'
        }).finally(function() {
            if (window.location.pathname !== '/apps/login') {
                window.location.href = '/apps/login';
            }
        });
    }

    function resetInactivityTimer() {
        if (inactivityTimer) {
            clearTimeout(inactivityTimer);
        }
        inactivityTimer = setTimeout(logoutAfterInactivity, SESSION_TIMEOUT_MS);
    }

    function markInternalNavigation() {
        internalNavigation = true;
        window.setTimeout(function() {
            internalNavigation = false;
        }, 100);
    }

    function handleBeforeUnload() {
        if (internalNavigation) {
            return;
        }
        sendLogoutBeacon();
    }

    function handleLinkClick(event) {
        var link = event.target.closest('a[href]');
        if (!link) {
            return;
        }
        if (link.target && link.target !== '_self') {
            return;
        }
        var href = link.getAttribute('href');
        if (!href || href.indexOf('javascript:') === 0 || href.indexOf('#') === 0) {
            return;
        }
        try {
            var url = new URL(href, window.location.href);
            if (url.origin === window.location.origin) {
                markInternalNavigation();
            }
        } catch (err) {
            markInternalNavigation();
        }
    }

    function initializeSessionManagement() {
        resetInactivityTimer();

        var events = ['mousemove', 'mousedown', 'keydown', 'scroll', 'touchstart'];
        events.forEach(function(eventName) {
            document.addEventListener(eventName, resetInactivityTimer, true);
        });

        document.addEventListener('click', handleLinkClick, true);
        window.addEventListener('beforeunload', handleBeforeUnload, true);
        window.addEventListener('pagehide', function() {
            if (!internalNavigation) {
                sendLogoutBeacon();
            }
        }, true);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initializeSessionManagement);
    } else {
        initializeSessionManagement();
    }
})();
