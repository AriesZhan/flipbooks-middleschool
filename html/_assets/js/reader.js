
window.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-reader]').forEach((reader) => {
    const pages = Array.from(reader.querySelectorAll('[data-page]'));
    if (!pages.length) return;
    const prev = reader.querySelector('[data-action="prev"]');
    const next = reader.querySelector('[data-action="next"]');
    const counter = reader.querySelector('[data-counter]');
    const storageKey = reader.getAttribute('data-storage-key') || '';
    let current = 0;
    const saved = storageKey ? Number(localStorage.getItem(storageKey)) : NaN;
    if (!Number.isNaN(saved) && saved >= 0 && saved < pages.length) current = saved;
    const render = () => {
      pages.forEach((page, index) => { page.hidden = index !== current; });
      if (counter) counter.textContent = `${current + 1} / ${pages.length}`;
      if (prev) prev.disabled = current === 0;
      if (next) next.disabled = current === pages.length - 1;
      if (storageKey) localStorage.setItem(storageKey, String(current));
    };
    prev?.addEventListener('click', () => { if (current > 0) { current -= 1; render(); } });
    next?.addEventListener('click', () => { if (current < pages.length - 1) { current += 1; render(); } });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'ArrowLeft' && current > 0) { current -= 1; render(); }
      if (event.key === 'ArrowRight' && current < pages.length - 1) { current += 1; render(); }
    });
    render();
  });
});
