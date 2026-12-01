/**
 * HamFit Auth helpers (frontend)
 * After Django auth is connected:
 * - Remove any localStorage-based login checks
 * - Rely on Django session + {% if user.is_authenticated %}
 * - Logout is handled by POST form to accounts:logout
 */
(function () {
  'use strict';

  if (typeof console !== 'undefined') {
    console.info(
      '[HamFit] Frontend auth is integration-ready. ' +
      'Replace any remaining localStorage demo logic with Django session authentication.'
    );
  }

  // Password visibility toggles
  document.addEventListener('click', function (e) {
    const btn = e.target.closest('.password-toggle');
    if (!btn) return;
    const wrap = btn.closest('.input-wrap');
    if (!wrap) return;
    const input = wrap.querySelector('input[type="password"], input[type="text"]');
    if (!input) return;
    if (input.type === 'password') {
      input.type = 'text';
      btn.setAttribute('aria-label', 'مخفی کردن رمز عبور');
    } else {
      input.type = 'password';
      btn.setAttribute('aria-label', 'نمایش رمز عبور');
    }
  });

  // Offline indicator
  function updateOnlineStatus() {
    const banner = document.getElementById('offline-banner');
    if (!banner) return;
    banner.hidden = navigator.onLine;
  }
  window.addEventListener('online', updateOnlineStatus);
  window.addEventListener('offline', updateOnlineStatus);
  document.addEventListener('DOMContentLoaded', updateOnlineStatus);
})();
