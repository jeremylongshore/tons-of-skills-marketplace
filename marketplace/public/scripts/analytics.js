/**
 * Analytics helper — sends custom events to Umami, the site's only analytics
 * (self-hosted at analytics.intentsolutions.io). Loaded by BaseLayout.astro.
 */
window.trackEvent = function trackEvent(eventName, params) {
  try {
    // Umami script is defer-loaded so window.umami may not exist on very early events
    if (window.umami && typeof window.umami.track === 'function') {
      window.umami.track(eventName, params);
    }
  } catch (e) {
    // Silently ignore analytics errors
  }
};

/**
 * services_click — one delegated listener for every link to Intent Solutions
 * services. Each such link carries data-services-cta="<placement>" (built in
 * src/lib/services-links.ts). page_type is the first path segment, so the
 * count can be read per template (plugins, skills, explore, blog, docs...).
 * Delegation keeps markup free of inline handlers (CSP inventory unchanged).
 */
document.addEventListener('click', function (event) {
  var target = event.target;
  if (!target || typeof target.closest !== 'function') return;
  var link = target.closest('a[data-services-cta]');
  if (!link) return;
  var segment = window.location.pathname.split('/').filter(Boolean)[0] || 'home';
  window.trackEvent('services_click', {
    placement: link.getAttribute('data-services-cta') || 'unknown',
    page_type: segment,
  });
});
