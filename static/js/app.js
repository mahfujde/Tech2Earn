/**
 * Tech2Earn v3.0 — Frontend JavaScript
 * Reading progress, subscribe handlers, and utilities.
 * Uses Alpine.js for reactive components via CDN.
 */

// ===== Reading Progress Bar =====
document.addEventListener('scroll', function() {
    const bar = document.getElementById('reading-progress');
    if (!bar) return;
    const scrollTop = window.scrollY;
    const docHeight = document.documentElement.scrollHeight - window.innerHeight;
    if (docHeight > 0) {
        const progress = Math.min((scrollTop / docHeight) * 100, 100);
        bar.style.width = progress + '%';
    }
});

// ===== HTMX Subscribe Response Handler =====
document.addEventListener('htmx:afterRequest', function(evt) {
    if (evt.detail.pathInfo && evt.detail.pathInfo.requestPath === '/subscribe') {
        try {
            const data = JSON.parse(evt.detail.xhr.responseText);
            if (data.success) {
                evt.detail.target.innerHTML = '<span class="text-green-400">✓ ' + data.message + '</span>';
                // Find and clear the form
                const form = evt.detail.elt;
                if (form && form.tagName === 'FORM') {
                    form.reset();
                }
            } else {
                evt.detail.target.innerHTML = '<span class="text-red-400">' + (data.message || 'Please try again.') + '</span>';
            }
        } catch(e) {
            // Response might be HTML, that's fine
        }
    }
});

// ===== Copy Link for Share Buttons =====
function copyToClipboard(text, btn) {
    navigator.clipboard.writeText(text).then(function() {
        const orig = btn.textContent;
        btn.textContent = 'Copied!';
        setTimeout(function() { btn.textContent = orig; }, 2000);
    });
}

// ===== Smooth Scroll for TOC Links =====
document.addEventListener('DOMContentLoaded', function() {
    var tocLinks = document.querySelectorAll('#toc-nav a');
    tocLinks.forEach(function(link) {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            var target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({ behavior: 'smooth', block: 'start' });
                // Update URL hash without jumping
                history.pushState(null, '', this.getAttribute('href'));
            }
        });
    });
});

// ===== Active TOC Highlighting =====
document.addEventListener('scroll', function() {
    var headings = document.querySelectorAll('.blog-content h2, .blog-content h3');
    var tocLinks = document.querySelectorAll('#toc-nav a');
    if (!headings.length || !tocLinks.length) return;

    var current = '';
    headings.forEach(function(h) {
        var top = h.getBoundingClientRect().top;
        if (top < 120) {
            current = '#' + h.id;
        }
    });

    tocLinks.forEach(function(link) {
        link.classList.remove('text-indigo-300', 'font-medium');
        if (link.getAttribute('href') === current) {
            link.classList.add('text-indigo-300', 'font-medium');
        }
    });
});
