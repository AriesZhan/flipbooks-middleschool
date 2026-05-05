
window.addEventListener('DOMContentLoaded', () => {
  const footer = document.createElement('footer');
  footer.className = 'site-footer';
  const contentRootLabel = document.body.dataset.contentRootLabel || 'content';
  footer.innerHTML = `<div>Generated from <code>${contentRootLabel}</code> · Apple-inspired educational reading UI</div>`;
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

  const contentVersionHref = document.body.dataset.contentVersionHref || '';
  const contentUpdateHref = document.body.dataset.contentUpdateHref || '';
  const loadContentVersionState = async () => {
    if (!contentVersionHref || !contentUpdateHref) return;
    try {
      const [versionResponse, updateResponse] = await Promise.all([
        fetch(contentVersionHref),
        fetch(contentUpdateHref),
      ]);
      const versionData = await versionResponse.json();
      const updateData = await updateResponse.json();
      const storagePrefix = document.body.dataset.contentStoragePrefix || 'content';
      if (versionData && versionData.version) {
        localStorage.setItem(`content::${storagePrefix}::embeddedVersion`, String(versionData.version));
      }
      const remoteConfig = updateData && updateData.remote ? updateData.remote : null;
      if (remoteConfig && remoteConfig.enabled && remoteConfig.manifestUrl) {
        fetch(remoteConfig.manifestUrl).then((response) => response.json()).then((remoteMeta) => {
          const remoteVersion = remoteMeta && remoteMeta.version ? String(remoteMeta.version) : '';
          if (remoteVersion) {
            localStorage.setItem(`content::${storagePrefix}::remoteVersion`, remoteVersion);
            if (versionData && versionData.version && remoteVersion !== String(versionData.version)) {
              console.info('[content-update] remote version available', remoteVersion);
            }
          }
        }).catch((error) => {
          console.warn('[content-update] remote version check skipped', error);
        });
      }
    } catch (error) {
      console.warn('[content-update] embedded version load skipped', error);
    }
  };
  loadContentVersionState();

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
