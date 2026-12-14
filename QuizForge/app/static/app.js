// Небольшие клиентские улучшения: подтверждение потенциально опасных действий и fallback медиа.
document.querySelectorAll('form[action*="/generate"]').forEach(form => {
  form.addEventListener('submit', () => {
    const button = form.querySelector('button');
    if (button) { button.disabled = true; button.textContent = 'Создаём викторины…'; }
  });
});
