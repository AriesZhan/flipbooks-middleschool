
window.addEventListener('DOMContentLoaded', () => {
  const footer = document.createElement('footer');
  footer.className = 'site-footer';
  footer.innerHTML = '<div>Generated from <code>content/math</code> · Apple-inspired educational reading UI</div>';
  document.body.appendChild(footer);

  const serviceWorkerHref = document.body.dataset.swHref || '';
  if ('serviceWorker' in navigator && serviceWorkerHref) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register(serviceWorkerHref).then((registration) => {
        console.info('[pwa] service worker ready', registration.scope);
      }).catch((error) => {
        console.error('[pwa] service worker registration failed', error);
      });
    }, { once: true });
  }

  document.querySelectorAll('[data-global-tree-layout]').forEach((layout) => {
    const treeToggle = document.querySelector('[data-global-tree-toggle]');
    const treePanel = layout.querySelector('[data-global-tree-panel]');
    const treeBackdrop = layout.querySelector('[data-global-tree-backdrop]');
    const treeClosers = Array.from(layout.querySelectorAll('[data-global-tree-close]'));
    if (!treeToggle || !treePanel || !treeBackdrop) return;
    const closeTree = () => {
      treePanel.classList.remove('is-open');
      treeBackdrop.classList.remove('is-open');
      treeToggle.setAttribute('aria-expanded', 'false');
    };
    const openTree = () => {
      treePanel.classList.add('is-open');
      treeBackdrop.classList.add('is-open');
      treeToggle.setAttribute('aria-expanded', 'true');
    };
    treeToggle.addEventListener('click', () => {
      if (treePanel.classList.contains('is-open')) closeTree();
      else openTree();
    });
    treeClosers.forEach((closer) => closer.addEventListener('click', closeTree));
  });
});
