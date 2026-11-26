const form = document.querySelector("#shorten");
const content = document.querySelector("#content");
const busy = document.querySelector("#busy");
const message = document.querySelector("#message");
const result = document.querySelector("#result");
const shortUrl = document.querySelector("#short-url");
const copyStatus = document.querySelector("#copy-status");
const submitButton = document.querySelector("#submit");
const clearButton = document.querySelector("#clear");
let completed = false;

function updateSubmitState() {
  submitButton.disabled = completed || content.inert || !form.elements.url.value.trim();
}

form.elements.url.addEventListener("input", updateSubmitState);
window.addEventListener("pageshow", updateSubmitState);
updateSubmitState();

clearButton.addEventListener("click", () => {
  for (const name of fields) {
    const field = form.elements[name];
    if (field.type === "checkbox") field.checked = false;
    else field.value = "";
    field.removeAttribute("aria-invalid");
    document.getElementById(`${name}-error`).textContent = "";
  }
  completed = false;
  clearButton.hidden = true;
  result.hidden = true;
  shortUrl.value = "";
  copyStatus.textContent = "";
  message.textContent = "";
  message.classList.remove("text-danger", "fw-bold");
  updateSubmitState();
  form.elements.url.focus();
});

const fields = ["url", "description", "one_time"];
const requestTimeoutMs = 30_000;

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (content.inert || completed || !form.elements.url.value.trim()) return;

  const previousFocus = document.activeElement;
  const data = new FormData(form);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), requestTimeoutMs);
  let feedback = "";
  let errors = {};
  let address = "";

  message.textContent = "";
  message.classList.remove("text-danger", "fw-bold");
  copyStatus.textContent = "";
  result.hidden = true;
  content.inert = true;
  updateSubmitState();
  busy.hidden = false;

  try {
    const response = await fetch(form.dataset.apiUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": data.get("csrfmiddlewaretoken"),
      },
      body: JSON.stringify({
        url: data.get("url"),
        description: data.get("description"),
        one_time: data.has("one_time"),
      }),
      signal: controller.signal,
    });

    if (response.status === 201) {
      const payload = await response.json();
      address = payload.short_url;
      feedback = "Короткая ссылка готова.";
    } else if (response.status === 400) {
      const payload = await response.json();
      errors = payload.errors;
      feedback = errors.request || "Проверьте введённые данные.";
    } else {
      feedback = "Не удалось создать ссылку. Попробуйте ещё раз.";
    }
  } catch {
    // Автоповтор мог бы создать дубль: при таймауте сервер мог уже сохранить ссылку.
    feedback = controller.signal.aborted
      ? "Время ожидания истекло. Сервер мог успеть создать ссылку."
      : "Не удалось получить ответ. Проверьте соединение и попробуйте ещё раз.";
  } finally {
    clearTimeout(timeout);
    busy.hidden = true;
    content.inert = false;
  }

  for (const name of fields) {
    const error = errors[name] || "";
    document.getElementById(`${name}-error`).textContent = error;
    form.elements[name].setAttribute("aria-invalid", String(Boolean(error)));
  }
  message.textContent = feedback;
  message.classList.toggle("text-danger", !address);
  message.classList.toggle("fw-bold", !address);
  if (address) {
    shortUrl.value = address;
    result.hidden = false;
    // Повторное создание требует очистки, чтобы случайный клик не создал дубль.
    completed = true;
    clearButton.hidden = false;
  }
  updateSubmitState();
  const invalidField = fields.find((name) => errors[name]);
  (address ? clearButton : invalidField ? form.elements[invalidField] : previousFocus).focus();
});

document.querySelector("#copy").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(shortUrl.value);
    copyStatus.textContent = "Ссылка скопирована.";
  } catch {
    shortUrl.focus();
    shortUrl.select();
    copyStatus.textContent = "Скопируйте выделенный адрес вручную.";
  }
});
