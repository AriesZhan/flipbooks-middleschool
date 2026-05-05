
window.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-reader]').forEach((reader) => {
    const desktopPages = Array.from(reader.querySelectorAll('[data-page-desktop]'));
    const mobilePages = Array.from(reader.querySelectorAll('[data-page-mobile]'));
    const pages = desktopPages.length ? desktopPages : mobilePages;
    if (!pages.length) return;
    const prev = reader.querySelector('[data-action="prev"]');
    const next = reader.querySelector('[data-action="next"]');
    const counter = reader.querySelector('[data-counter]');
    const mobileTrack = reader.querySelector('[data-mobile-track]');
    const treeNodes = Array.from(document.querySelectorAll('[data-global-tree-node]'));
    const treeToggle = document.querySelector('[data-global-tree-toggle]');
    const treePanel = document.querySelector('[data-global-tree-panel]');
    const treeClosers = Array.from(document.querySelectorAll('[data-global-tree-close]'));
    const treeBackdrop = document.querySelector('[data-global-tree-backdrop]');
    const storageKey = reader.getAttribute('data-storage-key') || '';
    let current = 0;
    let syncingMobile = false;
    const saved = storageKey ? Number(localStorage.getItem(storageKey)) : NaN;
    if (!Number.isNaN(saved) && saved >= 0 && saved < pages.length) current = saved;
    const closeTree = () => {
      treePanel?.classList.remove('is-open');
      treeBackdrop?.classList.remove('is-open');
      if (treeToggle) treeToggle.setAttribute('aria-expanded', 'false');
    };
    const openTree = () => {
      treePanel?.classList.add('is-open');
      treeBackdrop?.classList.add('is-open');
      if (treeToggle) treeToggle.setAttribute('aria-expanded', 'true');
    };
    const syncDesktop = () => {
      desktopPages.forEach((page, index) => { page.hidden = index !== current; });
    };
    const syncMobile = (behavior = 'auto') => {
      if (!mobilePages.length) return;
      syncingMobile = true;
      mobilePages[current]?.scrollIntoView({ behavior, block: 'nearest', inline: 'start' });
      window.setTimeout(() => { syncingMobile = false; }, behavior === 'smooth' ? 240 : 80);
    };
    const syncTree = () => {
      const ownerId = pages[current]?.dataset.ownerId || '';
      treeNodes.forEach((node) => {
        node.classList.toggle('is-active', node.dataset.ownerId === ownerId);
      });
    };
    const render = (options = {}) => {
      const shouldScrollMobile = Boolean(options.scrollMobile);
      const behavior = options.behavior || 'auto';
      syncDesktop();
      if (counter) counter.textContent = `${current + 1} / ${pages.length}`;
      if (prev) prev.disabled = current === 0;
      if (next) next.disabled = current === pages.length - 1;
      if (storageKey) localStorage.setItem(storageKey, String(current));
      syncTree();
      if (shouldScrollMobile) syncMobile(behavior);
    };
    prev?.addEventListener('click', () => {
      if (current > 0) {
        current -= 1;
        render({ scrollMobile: true, behavior: 'smooth' });
      }
    });
    next?.addEventListener('click', () => {
      if (current < pages.length - 1) {
        current += 1;
        render({ scrollMobile: true, behavior: 'smooth' });
      }
    });
    treeToggle?.addEventListener('click', () => {
      if (treePanel?.classList.contains('is-open')) closeTree();
      else openTree();
    });
    treeClosers.forEach((closer) => closer.addEventListener('click', closeTree));
    treeNodes.forEach((node) => {
      node.addEventListener('click', () => {
        const target = Number(node.dataset.targetPage || '1');
        if (!Number.isNaN(target) && target >= 1 && target <= pages.length) {
          current = target - 1;
          render({ scrollMobile: true, behavior: 'smooth' });
          closeTree();
        }
      });
    });
    document.addEventListener('keydown', (event) => {
      if (event.target instanceof HTMLElement && ['INPUT', 'TEXTAREA'].includes(event.target.tagName)) return;
      if (event.key === 'Escape') closeTree();
      if (event.key === 'ArrowLeft' && current > 0) {
        current -= 1;
        render({ scrollMobile: true, behavior: 'smooth' });
      }
      if (event.key === 'ArrowRight' && current < pages.length - 1) {
        current += 1;
        render({ scrollMobile: true, behavior: 'smooth' });
      }
    });
    mobileTrack?.addEventListener('scroll', () => {
      if (syncingMobile) return;
      let nextIndex = current;
      let minOffset = Number.POSITIVE_INFINITY;
      mobilePages.forEach((page, index) => {
        const offset = Math.abs(page.offsetLeft - mobileTrack.scrollLeft);
        if (offset < minOffset) {
          minOffset = offset;
          nextIndex = index;
        }
      });
      if (nextIndex !== current) {
        current = nextIndex;
        render({ scrollMobile: false });
      }
    }, { passive: true });
    render({ scrollMobile: false });
    if (mobilePages.length && window.matchMedia('(max-width: 1023px)').matches) {
      syncMobile('auto');
    }
  });
});
