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
 * A link under a plugin, skill or post also says which service was matched
 * and what kind of page it sat on. Delegation keeps markup free of inline
 * handlers (CSP inventory unchanged).
 *
 * result_opened — a visitor opened a result card on Explore or Skills. It
 * records the kind of result, its category, its position in the list and
 * whether a search was active. It never records what was typed.
 */
function pageType() {
  return window.location.pathname.split('/').filter(Boolean)[0] || 'home';
}

document.addEventListener('click', function (event) {
  var target = event.target;
  if (!target || typeof target.closest !== 'function') return;

  var link = target.closest('a[data-services-cta]');
  if (link) {
    var data = {
      placement: link.getAttribute('data-services-cta') || 'unknown',
      page_type: pageType(),
    };
    var service = link.getAttribute('data-services-service');
    var artifactType = link.getAttribute('data-services-artifact');
    if (service) data.service = service;
    if (artifactType) data.artifact_type = artifactType;
    window.trackEvent('services_click', data);
    return;
  }

  var card = target.closest('[data-item-id] > a.pcard');
  if (card) {
    var item = card.parentElement;
    var siblings = item.parentElement ? item.parentElement.children : [];
    var searched = false;
    try {
      searched = new URLSearchParams(window.location.search).has('q');
    } catch (e) {
      /* no query string support: report as not searched */
    }
    window.trackEvent('result_opened', {
      item_type: item.getAttribute('data-type') || 'unknown',
      category: item.getAttribute('data-category') || 'unknown',
      position: Array.prototype.indexOf.call(siblings, item) + 1,
      searched: searched ? 'yes' : 'no',
      page_type: pageType(),
    });
  }
});
