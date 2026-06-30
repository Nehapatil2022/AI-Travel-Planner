const chatForm = document.querySelector("#chatForm");
const chatInput = document.querySelector("#chatInput");
const chatWindow = document.querySelector("#chatWindow");
const quickPrompts = document.querySelectorAll("[data-prompt]");

function addMessage(text, type) {
  if (!chatWindow) return;
  const bubble = document.createElement("div");
  bubble.className = `chat-bubble ${type}`;
  bubble.textContent = text;
  chatWindow.appendChild(bubble);
  chatWindow.scrollTop = chatWindow.scrollHeight;
}

function askChat(prompt) {
  if (!chatInput || !chatForm) return;
  chatInput.value = prompt;
  chatForm.requestSubmit();
}

function addImages(images = []) {
  if (!chatWindow || !images.length) return;
  const grid = document.createElement("div");
  grid.className = "chat-image-grid";

  images.forEach((image) => {
    const card = document.createElement("article");
    card.className = "chat-image-card";

    const img = document.createElement("img");
    img.src = image.url;
    img.alt = `${image.title} trip photo`;
    img.loading = "lazy";

    const body = document.createElement("div");
    const title = document.createElement("strong");
    title.textContent = image.title;
    const caption = document.createElement("span");
    caption.textContent = image.caption || "Saved trip photo";

    body.appendChild(title);
    body.appendChild(caption);
    card.appendChild(img);
    card.appendChild(body);
    grid.appendChild(card);
  });

  chatWindow.appendChild(grid);
  chatWindow.scrollTop = chatWindow.scrollHeight;
}

function addOptions(options = []) {
  if (!chatWindow || !options.length) return;
  const wrap = document.createElement("div");
  wrap.className = "chat-options";

  options.forEach((option) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = option.label;
    button.addEventListener("click", () => askChat(option.prompt));
    wrap.appendChild(button);
  });

  chatWindow.appendChild(wrap);
  chatWindow.scrollTop = chatWindow.scrollHeight;
}

if (chatForm) {
  chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const message = chatInput.value.trim();
    if (!message) return;

    addMessage(message, "user");
    chatInput.value = "";
    chatInput.disabled = true;

    try {
      const response = await fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
      });
      const data = await response.json();
      addMessage(data.reply || "I could not answer that yet.", "bot");
      addImages(data.images);
      addOptions(data.options);
    } catch (error) {
      addMessage("Chat service is unavailable. Please try again.", "bot");
    } finally {
      chatInput.disabled = false;
      chatInput.focus();
    }
  });
}

quickPrompts.forEach((button) => {
  button.addEventListener("click", () => {
    askChat(button.dataset.prompt);
  });
});
