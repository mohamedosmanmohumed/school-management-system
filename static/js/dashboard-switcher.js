// Dashboard switching functionality (only for developer mode)
// This file is included conditionally in base.html

function switchDashboard(dashboardType) {
    const dashboard = dashboardData[dashboardType];
    if (!dashboard) return;

    // Update current dashboard indicator
    const indicator = document.getElementById('current-dashboard-name');
    if (indicator) {
        indicator.textContent = dashboard.name;
    }

    // Update sidebar navigation
    const desktopNav = document.querySelector('aside nav');
    const mobileNav = document.querySelector('#mobile-drawer nav');
    
    if (desktopNav) {
        // Clear existing nav content (except the nav container itself)
        const existingLinks = desktopNav.querySelectorAll('.nav-link');
        const existingHeadings = desktopNav.querySelectorAll('p');
        existingLinks.forEach(link => link.remove());
        existingHeadings.forEach(heading => heading.remove());
        
        // Add new navigation content
        desktopNav.insertAdjacentHTML('beforeend', dashboard.navContent);
    }

    if (mobileNav) {
        // Clear existing mobile nav content
        const existingMobileLinks = mobileNav.querySelectorAll('.nav-link');
        const existingMobileHeadings = mobileNav.querySelectorAll('p');
        existingMobileLinks.forEach(link => link.remove());
        existingMobileHeadings.forEach(heading => heading.remove());
        
        // Add new navigation content
        mobileNav.insertAdjacentHTML('beforeend', dashboard.navContent);
    }

    // Update role labels in both desktop and mobile sidebars
    const roleLabels = document.querySelectorAll('.text-[9px].font-bold.text-slate-400.uppercase.tracking-[0.2em]');
    roleLabels.forEach(label => {
        if (label.textContent.includes('Core') || label.textContent.includes('Engine') || 
            label.textContent.includes('Suite') || label.textContent.includes('Portal') || 
            label.textContent.includes('Console')) {
            label.textContent = dashboard.roleLabel;
        }
    });

    // Update active state for dashboard switcher buttons
    document.querySelectorAll('.dashboard-switcher').forEach(btn => {
        btn.classList.remove('ring-2', 'ring-violet-500', 'ring-offset-2');
    });
    
    const activeBtn = document.querySelector(`[data-dashboard="${dashboardType}"]`);
    if (activeBtn) {
        activeBtn.classList.add('ring-2', 'ring-violet-500', 'ring-offset-2');
    }

    // Re-attach mobile menu close functionality to new nav links
    document.querySelectorAll('#mobile-drawer a').forEach(function(link) {
        link.addEventListener('click', closeMobileMenu);
    });

    // Re-highlight active nav links
    const currentPath = window.location.pathname;
    document.querySelectorAll('.nav-link').forEach(function(link) {
        link.classList.remove('active');
        if (link.getAttribute('href') === currentPath) {
            link.classList.add('active');
        }
    });

    // Store current dashboard in localStorage
    localStorage.setItem('developerActiveDashboard', dashboardType);

    // Navigate to the selected dashboard with developer mode parameter
    const url = new URL(dashboard.url, window.location.origin);
    url.searchParams.set('developer_mode', 'true');
    window.location.href = url.toString();
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    // Restore last selected dashboard
    const savedDashboard = localStorage.getItem('developerActiveDashboard');
    if (savedDashboard && dashboardData[savedDashboard]) {
        // Update current dashboard indicator
        const indicator = document.getElementById('current-dashboard-name');
        if (indicator) {
            indicator.textContent = dashboardData[savedDashboard].name;
        }
        
        // Update active state for dashboard switcher buttons
        document.querySelectorAll('.dashboard-switcher').forEach(btn => {
            btn.classList.remove('ring-2', 'ring-violet-500', 'ring-offset-2');
        });
        
        const activeBtn = document.querySelector(`[data-dashboard="${savedDashboard}"]`);
        if (activeBtn) {
            activeBtn.classList.add('ring-2', 'ring-violet-500', 'ring-offset-2');
        }
    }
});
