for (const form of document.querySelectorAll("[data-delete-link]")) {
  form.addEventListener("submit", (event) => {
    if (!window.confirm("Удалить короткую ссылку?")) {
      event.preventDefault();
    }
  });
}
