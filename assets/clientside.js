if (!window.dash_clientside) {
    window.dash_clientside = {};
}

window.dash_clientside.clientside = Object.assign(window.dash_clientside.clientside || {}, {
    printPage: function(n_clicks) {
        if (n_clicks) {
            window.print();
        }
        return '';
    },
    
    // Mobile navigation dropdown toggle
    toggleSidebar: function(n_clicks, sidebar_expanded) {
        const sidebar = document.getElementById('main-sidebar');
        const isMobile = window.innerWidth <= 768;
        const isHomepage = window.location.pathname === '/';
        const isInitial = n_clicks === undefined || n_clicks === null || n_clicks === 0;
        let newSidebarStyle;
        let newContentStyle;
        let newSidebarState = sidebar_expanded === undefined || sidebar_expanded === null ? true : sidebar_expanded;
        let navClasses;

        if (isInitial) {
            if (isMobile || isHomepage) {
                newSidebarStyle = {
                    display: 'none',
                    position: 'fixed',
                    width: '100%',
                    left: '0',
                    right: '0',
                    top: '40px',
                    height: 'auto',
                    maxHeight: '0',
                    overflow: 'hidden',
                    opacity: 0,
                    transform: 'translateY(-10px)',
                    transition: 'all 0.3s cubic-bezier(0.4, 0, 0.2, 1)',
                    boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
                    borderBottom: '1px solid rgba(255, 255, 255, 0.1)',
                    background: 'linear-gradient(135deg, #111d31 0%, #2c5aa0 100%)'
                };
                newContentStyle = {marginLeft: '0', marginTop: '40px', minHeight: 'calc(100vh - 40px)', transition: 'margin-left 0.3s'};
                navClasses = 'nav-text';
                return [
                    newSidebarStyle,
                    newContentStyle,
                    newSidebarState,
                    navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses
                ];
            }
            newSidebarStyle = {
                width: '60px',
                zIndex: 1000,
                transition: 'all 0.3s',
                top: '40px',
                backgroundColor: '#092F53'
            };
            newContentStyle = {marginLeft: '60px', marginTop: '40px', minHeight: 'calc(100vh - 60px)', transition: 'margin-left 0.3s'};
            newSidebarState = true;
            navClasses = 'd-none';
            return [
                newSidebarStyle,
                newContentStyle,
                newSidebarState,
                navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses
            ];
        }

        if (isMobile && sidebar) {
            const menuOpen = sidebar.classList.toggle('mobile-nav-open');
            newSidebarState = sidebar_expanded;
            navClasses = 'nav-text';
            newContentStyle = {marginLeft: '0', marginTop: '40px', minHeight: 'calc(100vh - 40px)', transition: 'margin-left 0.3s'};

            if (menuOpen) {
                newSidebarStyle = {
                    display: 'block',
                    position: 'fixed',
                    width: '100%',
                    left: '0',
                    right: '0',
                    top: '40px',
                    height: 'auto',
                    maxHeight: '70vh',
                    overflow: 'auto',
                    opacity: 1,
                    transform: 'translateY(0)',
                    transition: 'all 0.3s cubic-bezier(0.4, 0, 0.2, 1)',
                    boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
                    borderBottom: '1px solid rgba(255, 255, 255, 0.1)',
                    background: 'linear-gradient(135deg, #111d31 0%, #2c5aa0 100%)'
                };
            } else {
                newSidebarStyle = {
                    display: 'none',
                    position: 'fixed',
                    width: '100%',
                    left: '0',
                    right: '0',
                    top: '40px',
                    height: 'auto',
                    maxHeight: '0',
                    overflow: 'hidden',
                    opacity: 0,
                    transform: 'translateY(-10px)',
                    transition: 'all 0.3s cubic-bezier(0.4, 0, 0.2, 1)',
                    boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
                    borderBottom: '1px solid rgba(255, 255, 255, 0.1)',
                    background: 'linear-gradient(135deg, #111d31 0%, #2c5aa0 100%)'
                };
            }

            return [
                newSidebarStyle,
                newContentStyle,
                newSidebarState,
                navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses
            ];
        }

        const isExpanded = sidebar_expanded !== undefined && sidebar_expanded !== null ? sidebar_expanded : true;
        if (isExpanded) {
            newSidebarStyle = {
                width: '250px',
                zIndex: 1000,
                transition: 'all 0.3s',
                top: '40px',
                backgroundColor: '#092F53',
                maxHeight: 'none',
                overflow: 'auto',
                opacity: 1,
                transform: 'translateY(0)'
            };
            newContentStyle = {marginLeft: '250px', marginTop: '40px', minHeight: 'calc(100vh - 60px)', transition: 'margin-left 0.3s'};
            newSidebarState = false;
            navClasses = 'nav-text';
        } else {
            if (isHomepage) {
                newSidebarStyle = {
                    display: 'none',
                    position: 'fixed',
                    width: '100%',
                    left: '0',
                    right: '0',
                    top: '40px',
                    height: 'auto',
                    maxHeight: '0',
                    overflow: 'hidden',
                    opacity: 0,
                    transform: 'translateY(-10px)',
                    transition: 'all 0.3s cubic-bezier(0.4, 0, 0.2, 1)',
                    boxShadow: '0 4px 12px rgba(0, 0, 0, 0.15)',
                    borderBottom: '1px solid rgba(255, 255, 255, 0.1)',
                    background: 'linear-gradient(135deg, #111d31 0%, #2c5aa0 100%)'
                };
                newContentStyle = {marginLeft: '0', marginTop: '40px', minHeight: 'calc(100vh - 60px)', transition: 'margin-left 0.3s'};
            } else {
                newSidebarStyle = {
                    width: '60px',
                    zIndex: 1000,
                    transition: 'all 0.3s',
                    top: '40px',
                    backgroundColor: '#092F53'
                };
                newContentStyle = {marginLeft: '60px', marginTop: '40px', minHeight: 'calc(100vh - 60px)', transition: 'margin-left 0.3s'};
            }
            newSidebarState = true;
            navClasses = 'd-none';
        }

        return [
            newSidebarStyle,
            newContentStyle,
            newSidebarState,
            navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses, navClasses
        ];
    },

    // Close mobile nav when a link is clicked (on mobile)
    closeMobileNavOnLinkClick: function() {
        // Check if we're on mobile
        if (window.innerWidth <= 768) {
            const sidebar = document.getElementById('main-sidebar');
            const navLinks = document.querySelectorAll('#main-sidebar .nav-link');
             
            navLinks.forEach(link => {
                link.addEventListener('click', function() {
                    if (sidebar) {
                        sidebar.classList.remove('mobile-nav-open');
                        sidebar.style.display = 'none';
                        sidebar.style.maxHeight = '0';
                        sidebar.style.opacity = '0';
                        sidebar.style.transform = 'translateY(-10px)';
                    }
                });
            });
        }
        return true;
    },

    // Close mobile nav when clicking outside
    closeMobileNavOnOutsideClick: function() {
        const sidebar = document.getElementById('main-sidebar');
        const toggleBtn = document.getElementById('sidebar-toggle');
         
        if (sidebar && toggleBtn) {
            document.addEventListener('click', function(event) {
                const isClickInsideSidebar = sidebar.contains(event.target);
                const isClickOnToggle = toggleBtn.contains(event.target);
                 
                if (!isClickInsideSidebar && !isClickOnToggle && window.innerWidth <= 768) {
                    sidebar.classList.remove('mobile-nav-open');
                    sidebar.style.display = 'none';
                    sidebar.style.maxHeight = '0';
                    sidebar.style.opacity = '0';
                    sidebar.style.transform = 'translateY(-10px)';
                }
            });
        }
        return true;
    }
});
