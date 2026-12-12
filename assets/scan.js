/* Dec 12: QR scan counter for pages that don't load site.js (redirect pages, the family tree, 404).
   A visit tagged ?utm_source=… or ?src=… is sent once to the website script → CRM Master › WEB · QR Scans.
   Uses sendBeacon so it still goes through when the page redirects straight away. */
(function () {
  try {
    var q = new URLSearchParams(location.search), src = q.get('src') || q.get('utm_source');
    if (!src) return;
    var k = ''; try { k = localStorage.getItem('rb_scan_k') || ''; if (!k) { k = Date.now().toString(36) + Math.random().toString(36).slice(2, 8); localStorage.setItem('rb_scan_k', k); } } catch (e) {}
    var u = 'https://script.google.com/macros/s/AKfycbyFdZ_66UyH91jjrsUxAEfjj0xXy6J_MzsqPw8YAqeX-p__QlIE4yfAfFKEQ9g26njELg/exec';
    var d = { action: 'scan', src: src, m: q.get('utm_medium') || '', o: q.get('o') || '', s: q.get('s') || '', pg: location.pathname, k: k };
    var sent = false;
    try { sent = navigator.sendBeacon && navigator.sendBeacon(u, new Blob([JSON.stringify(d)], { type: 'text/plain' })); } catch (e) {}
    if (!sent) new Image().src = u + '?' + new URLSearchParams(d).toString();
  } catch (e) {}
})();
