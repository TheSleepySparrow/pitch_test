const form = document.querySelector('#upload');
const content = document.querySelector('#content');
const busy = document.querySelector('#busy');

if (form) {
  const fileInput = form.elements.image;
  const submitButton = form.querySelector('[type="submit"]');
  const clearButton = document.querySelector('#clear-upload');
  // Успешную отправку разрешаем повторить только после явной очистки.
  let uploaded = false;
  const updateSubmitButton = () => {
    submitButton.disabled = uploaded || content.inert || fileInput.files.length === 0;
  };
  clearButton.addEventListener('click', () => {
    form.reset();
    fileInput.value = '';
    form.elements.description.value = '';
    uploaded = false;
    clearButton.hidden = true;
    fileInput.disabled = false;
    form.elements.description.disabled = false;
    const message = document.querySelector('#message');
    message.textContent = '';
    message.classList.remove('text-danger', 'fw-bold');
    document.querySelector('#copy-status').textContent = '';
    document.querySelector('#result').hidden = true;
    for (const name of ['image', 'description']) {
      document.getElementById(`${name}-error`).textContent = '';
      form.elements[name].removeAttribute('aria-invalid');
    }
    for (const id of ['view-url', 'file-url']) document.getElementById(id).value = '';
    for (const id of ['view-link', 'file-link']) document.getElementById(id).setAttribute('href', '#');
    updateSubmitButton();
    fileInput.focus();
  });
  fileInput.addEventListener('change', updateSubmitButton);
  // Возврат из кеша браузера может восстановить выбранный файл.
  window.addEventListener('pageshow', updateSubmitButton);
  updateSubmitButton();
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (uploaded || content.inert || fileInput.files.length === 0) return;
    const previousFocus = document.activeElement;
    const data = new FormData(form);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30_000);
    const message = document.querySelector('#message');
    const result = document.querySelector('#result');
    let feedback = '';
    let errors = {};
    let payload = null;
    message.textContent = '';
    document.querySelector('#copy-status').textContent = '';
    result.hidden = true;
    // Перекрытие мыши спиннером не блокирует клавиатуру, поэтому нужен inert.
    content.inert = true;
    content.setAttribute('aria-busy', 'true');
    updateSubmitButton();
    busy.hidden = false;
    try {
      const response = await fetch(form.dataset.apiUrl, {
        method: 'POST',
        headers: { 'X-CSRFToken': data.get('csrfmiddlewaretoken') },
        body: data,
        signal: controller.signal,
      });
      if (response.status === 201) {
        payload = await response.json();
        uploaded = true;
        feedback = 'Картинка загружена.';
      } else if ([400, 403].includes(response.status)) {
        const failure = await response.json();
        errors = failure.errors || {};
        feedback = errors.request || 'Проверьте введённые данные.';
      } else {
        feedback = 'Не удалось загрузить картинку. Попробуйте ещё раз.';
      }
    } catch {
      // Автоповтор может создать дубль, если сервер сохранил файл до обрыва ответа.
      feedback = controller.signal.aborted
        ? 'Время ожидания истекло. Сервер мог успеть сохранить картинку. Проверьте список перед повторной загрузкой.'
        : 'Не удалось получить ответ. Проверьте соединение и список картинок перед повторной загрузкой.';
    } finally {
      clearTimeout(timeout);
      busy.hidden = true;
      content.inert = false;
      content.setAttribute('aria-busy', 'false');
      updateSubmitButton();
    }
    for (const name of ['image', 'description']) {
      const error = errors[name] || '';
      document.getElementById(`${name}-error`).textContent = error;
      form.elements[name].setAttribute('aria-invalid', String(Boolean(error)));
    }
    message.textContent = feedback;
    message.classList.toggle('text-danger', !payload);
    message.classList.toggle('fw-bold', !payload);
    if (payload) {
      clearButton.hidden = false;
      fileInput.disabled = true;
      form.elements.description.disabled = true;
      document.querySelector('#view-url').value = payload.view_url;
      document.querySelector('#file-url').value = payload.file_url;
      document.querySelector('#view-link').href = payload.view_url;
      document.querySelector('#file-link').href = payload.file_url;
      result.hidden = false;
    }
    const invalidField = ['image', 'description'].find((name) => errors[name]);
    (payload ? clearButton : invalidField ? form.elements[invalidField] : previousFocus)?.focus();
  });
}

for (const button of document.querySelectorAll('[data-copy]')) {
  button.addEventListener('click', async () => {
    const input = document.getElementById(button.dataset.copy);
    const status = document.querySelector('#copy-status');
    try {
      await navigator.clipboard.writeText(input.value);
      status.textContent = 'Ссылка скопирована.';
    } catch {
      input.focus();
      input.select();
      status.textContent = 'Скопируйте выделенный адрес вручную.';
    }
  });
}
