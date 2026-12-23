// Applies the saved theme before first paint so dark-mode users do not see a light flash.
// It is a separate file (not inline) so the Content-Security-Policy can keep script-src 'self'.
// Keep the storage key and logic in sync with src/lib/theme.ts.
;(function () {
  var stored = localStorage.getItem('careerlens_theme')
  var dark =
    stored === 'dark' ||
    (stored !== 'light' && window.matchMedia('(prefers-color-scheme: dark)').matches)
  if (dark) document.documentElement.classList.add('dark')
})()
