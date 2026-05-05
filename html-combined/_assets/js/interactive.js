
window.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('script[data-interactive-payload]').forEach((script) => {
    const interactiveId = script.getAttribute('data-interactive-payload') || '';
    const mount = document.querySelector(`[data-interactive-id="${interactiveId}"]`);
    if (!mount) return;
    let payload = null;
    try {
      payload = JSON.parse(script.textContent || '{}');
    } catch (error) {
      return;
    }
    const normalizedAnswers = (payload.acceptedAnswers || []).map((item) => String(item).trim().toLowerCase());
    let stepIndex = 0;
    let hintVisible = false;
    const render = (feedback = '') => {
      const revealedSteps = (payload.steps || []).slice(0, stepIndex).map((step) => `<li>${step}</li>`).join('');
      mount.innerHTML = `
        <h3>互动练习</h3>
        <p>${payload.prompt || ''}</p>
        <div class="interactive-widget__actions">
          <button class="btn btn--secondary" type="button" data-interactive-reveal>${stepIndex >= (payload.steps || []).length ? '已全部展开' : '下一步提示'}</button>
          <button class="btn btn--secondary" type="button" data-interactive-hint>${hintVisible ? '隐藏提示' : '查看提示'}</button>
        </div>
        <ol class="interactive-widget__steps">${revealedSteps}</ol>
        ${hintVisible ? `<div class="interactive-widget__hint">${payload.hint || ''}</div>` : ''}
        <div class="interactive-widget__form">
          <input class="interactive-widget__input" type="text" placeholder="${payload.answerPrompt || '输入答案'}" data-interactive-input />
          <button class="btn btn--primary" type="button" data-interactive-check>校验答案</button>
        </div>
        <div class="interactive-widget__feedback">${feedback}</div>
      `;
      mount.querySelector('[data-interactive-reveal]')?.addEventListener('click', () => {
        stepIndex = Math.min(stepIndex + 1, (payload.steps || []).length);
        render();
      });
      mount.querySelector('[data-interactive-hint]')?.addEventListener('click', () => {
        hintVisible = !hintVisible;
        render();
      });
      mount.querySelector('[data-interactive-check]')?.addEventListener('click', () => {
        const input = mount.querySelector('[data-interactive-input]');
        const answer = String(input?.value || '').trim().toLowerCase();
        const hit = normalizedAnswers.includes(answer);
        const message = hit ? '答案正确，可以继续查看完整步骤。' : '答案未命中，可结合提示与分步解答继续尝试。';
        render(`<span class="${hit ? 'interactive-widget__feedback is-correct' : 'interactive-widget__feedback is-wrong'}">${message}</span>`);
      });
    };
    render();
  });
});
