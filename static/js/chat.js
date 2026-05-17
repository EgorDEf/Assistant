(function () {
    const chat = document.getElementById('chat');
    const form = document.getElementById('chat-form');
    const input = document.getElementById('chat-input');

    function escapeHtml(s) {
        return s.replace(/[&<>"']/g, c => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;',
            '"': '&quot;', "'": '&#39;'
        }[c]));
    }

    function appendMessage(text, isUser, imageUrl) {
        const wrap = document.createElement('div');
        wrap.className = 'd-flex mb-2 ' + (isUser ? 'justify-content-end' : 'justify-content-start');
        const bubble = document.createElement('div');
        bubble.className = 'p-2 rounded ' + (isUser ? 'bg-primary text-white' : 'bg-white border');
        bubble.style.maxWidth = '75%';
        bubble.style.whiteSpace = 'pre-wrap';
        bubble.innerHTML = escapeHtml(text);
        if (imageUrl) {
            const img = document.createElement('img');
            img.src = imageUrl;
            img.className = 'img-fluid rounded mt-2 d-block';
            bubble.appendChild(img);
        }
        wrap.appendChild(bubble);
        chat.appendChild(wrap);
        chat.scrollTop = chat.scrollHeight;
    }

    function parseStoredImage(text) {
        const m = text.match(/^([\s\S]*?)\n\[image\]\s+(\S+)$/);
        if (m) return {text: m[1], imageUrl: m[2]};
        return {text: text, imageUrl: null};
    }

    async function loadHistory() {
        try {
            const res = await fetch('/api/history');
            const data = await res.json();
            (data.messages || []).forEach(m => {
                if (m.is_user) {
                    appendMessage(m.text, true);
                } else {
                    const parsed = parseStoredImage(m.text);
                    appendMessage(parsed.text, false, parsed.imageUrl);
                }
            });
        } catch (e) {
            console.error('Не удалось загрузить историю', e);
        }
    }

    async function sendMessage(text) {
        appendMessage(text, true);
        try {
            const res = await fetch('/api/ask', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({text: text})
            });
            const data = await res.json();
            if (data.error) {
                appendMessage('Ошибка: ' + data.error, false);
            } else {
                appendMessage(data.answer, false, data.image_url);
            }
        } catch (e) {
            appendMessage('Ошибка соединения с сервером.', false);
        }
    }

    form.addEventListener('submit', e => {
        e.preventDefault();
        const text = input.value.trim();
        if (!text) return;
        input.value = '';
        sendMessage(text);
    });

    loadHistory();
})();
