// Run before the application/CSS is painted. Storage denial must not block UI.
(() => {
  let preference;
  try { preference = localStorage.getItem('prism.theme.v1'); } catch { /* private mode */ }
  const theme = preference === 'light' || preference === 'dark' ? preference : window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
})();
