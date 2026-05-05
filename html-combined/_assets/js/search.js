
window.addEventListener('DOMContentLoaded', async () => {
  const form = document.querySelector('[data-search-form]');
  const input = document.querySelector('[data-search-input]');
  const results = document.querySelector('[data-search-results]');
  if (!form || !input || !results) return;
  let entries = [];
  try {
    const searchIndexHref = document.body.dataset.searchIndexHref || '_data/search-core.json';
    const response = await fetch(searchIndexHref);
    entries = await response.json();
  } catch (error) {
    results.innerHTML = '<p class="search-empty">搜索索引暂时不可用。若当前处于离线状态，请先联网打开一次以完成缓存。</p>';
    return;
  }
  const render = (items) => {
    if (!items.length) {
      results.innerHTML = '<p class="search-empty">未找到匹配内容。</p>';
      return;
    }
    results.innerHTML = items.map((item) => {
      const keywords = Array.isArray(item.keywords) && item.keywords.length ? `<p class="search-empty">关键词：${item.keywords.slice(0, 4).join(' / ')}</p>` : '';
      const exampleText = item.exampleText ? `<p>${item.exampleText}</p>` : '';
      return `
<article class="card">
  <div class="page-tag">${item.type === 'chapter' ? '章节' : '知识点'} · ${item.grade} · ${item.volume || ''}</div>
  <h2><a href="${item.href}">${item.title}</a></h2>
  <p>${item.summary || ''}</p>
  ${exampleText}
  ${keywords}
</article>`;
    }).join('');
  };
  const run = () => {
    const keyword = input.value.trim().toLowerCase();
    if (!keyword) {
      render(entries.slice(0, 16));
      return;
    }
    const matches = entries.filter((item) => [item.title, item.summary || '', item.chapter || '', item.grade || '', item.volume || '', item.exampleText || '', ...(item.keywords || [])].join(' ').toLowerCase().includes(keyword));
    render(matches.slice(0, 60));
  };
  form.addEventListener('submit', (event) => { event.preventDefault(); run(); });
  input.addEventListener('input', run);
  render(entries.slice(0, 16));
});
