/**
 * HamFit Theme Manager
 * Supports light (default) and dark themes with localStorage persistence
 * and system preference detection.
 */
(function () {
  'use strict';

  const STORAGE_KEY = 'hamfit_theme';
  const root = document.documentElement;
  const metaTheme = document.getElementById('themeColorMeta');

  function getPreferredTheme() {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      if (stored === 'light' || stored === 'dark') return stored;
    } catch (e) {}
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    if (metaTheme) {
      metaTheme.content = theme === 'dark' ? '#080d12' : '#f7fbfc';
    }
    try {
      localStorage.setItem(STORAGE_KEY, theme);
    } catch (e) {}
    // Update toggle button state if present
    const toggle = document.getElementById('themeToggle');
    if (toggle) {
      toggle.setAttribute('aria-pressed', theme === 'dark' ? 'true' : 'false');
      toggle.setAttribute('aria-label', theme === 'dark' ? 'فعال‌سازی تم روشن' : 'فعال‌سازی تم تاریک');
    }
  }

  function toggleTheme() {
    const current = root.getAttribute('data-theme') || 'light';
    applyTheme(current === 'dark' ? 'light' : 'dark');
  }

  // Apply on load
  applyTheme(getPreferredTheme());

  // Bind toggle
  document.addEventListener('DOMContentLoaded', function () {
    const toggle = document.getElementById('themeToggle');
    if (toggle) {
      toggle.addEventListener('click', toggleTheme);
    }
  });

  // React to system preference changes when no manual preference
  try {
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function (e) {
      if (!localStorage.getItem(STORAGE_KEY)) {
        applyTheme(e.matches ? 'dark' : 'light');
      }
    });
  } catch (e) {}

  // Export for other scripts
  window.HamFitTheme = { applyTheme, toggleTheme, getPreferredTheme };
})();
