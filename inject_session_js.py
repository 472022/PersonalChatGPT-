with open('templates/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the opening of the <script> block
script_marker = "<script>"
idx = content.rfind(script_marker)  # last <script> tag (the main one)
if idx == -1:
    print("ERROR: script tag not found")
    exit(1)

# Insert session-management JS right after <script>
session_js = """
  /* ─────────────────────────────────────────────
     CHAT MEMORY / SESSION MANAGEMENT
  ───────────────────────────────────────────── */
  let currentSessionId = null;
  const historyListEl = document.getElementById('history-list');
  const newChatBtn    = document.getElementById('new-chat-btn');

  function formatDate(isoStr) {
    if (!isoStr) return '';
    const d = new Date(isoStr + 'Z');
    const now = new Date();
    const diff = (now - d) / 1000;
    if (diff < 60) return 'just now';
    if (diff < 3600) return Math.floor(diff/60) + 'm ago';
    if (diff < 86400) return Math.floor(diff/3600) + 'h ago';
    return Math.floor(diff/86400) + 'd ago';
  }

  async function loadSessionList() {
    try {
      const res = await fetch('/api/sessions');
      const sessions = await res.json();
      renderSessionList(sessions);
    } catch(e) { console.error('loadSessionList error', e); }
  }

  function renderSessionList(sessions) {
    historyListEl.innerHTML = '';
    if (!sessions || sessions.length === 0) {
      historyListEl.innerHTML = '<div class="history-empty">No chats yet</div>';
      return;
    }
    sessions.forEach(s => {
      const item = document.createElement('div');
      item.className = 'history-item' + (s.id === currentSessionId ? ' active' : '');
      item.dataset.sid = s.id;
      item.innerHTML = `
        <span class="history-item-title" title="${s.title}">${s.title}</span>
        <span class="history-item-date">${formatDate(s.updated_at)}</span>
        <button class="history-delete-btn" data-del-id="${s.id}" title="Delete chat">
          <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polyline points="3 6 5 6 21 6"></polyline>
            <path d="M19 6l-1 14H6L5 6"></path>
            <path d="M10 11v6M14 11v6"></path>
            <path d="M9 6V4h6v2"></path>
          </svg>
        </button>`;

      // Click to load session
      item.addEventListener('click', async (e) => {
        if (e.target.closest('.history-delete-btn')) return;
        await loadSession(s.id);
      });

      // Delete button
      item.querySelector('.history-delete-btn').addEventListener('click', async (e) => {
        e.stopPropagation();
        if (!confirm('Delete this chat?')) return;
        await fetch('/api/sessions/' + s.id, { method: 'DELETE' });
        if (currentSessionId === s.id) startNewChat();
        loadSessionList();
      });

      historyListEl.appendChild(item);
    });
  }

  async function loadSession(sid) {
    try {
      const res = await fetch('/api/sessions/' + sid);
      const data = await res.json();
      if (data.error) return;

      // Clear current chat UI
      chatEl.innerHTML = '';
      if (emptyEl) chatEl.appendChild(emptyEl);
      history.length = 0;
      attachedFiles.length = 0;
      previewArea.innerHTML = '';

      currentSessionId = sid;

      // Restore messages
      if (data.messages && data.messages.length > 0) {
        if (emptyEl) emptyEl.style.display = 'none';
        data.messages.forEach(msg => {
          let contentStr = msg.content;
          try { const p = JSON.parse(contentStr); if (Array.isArray(p)) contentStr = p.map(x=>x.text||'').join(' '); } catch(e){}
          if (msg.role === 'user') {
            addMessage('user', contentStr);
          } else {
            const wrap = document.createElement('div');
            wrap.className = 'message assistant';
            const bubble = document.createElement('div');
            bubble.className = 'bubble rendered';
            bubble.innerHTML = marked.parse(contentStr);
            wrap.appendChild(bubble);
            chatEl.appendChild(wrap);
          }
          history.push({ role: msg.role, content: msg.content });
        });
        scrollToBottom();
      }

      // If model was stored, switch to it
      if (data.session.model_id) {
        selectedModelId = data.session.model_id;
        if (modelSelect) modelSelect.value = selectedModelId;
      }

      // Highlight active session
      document.querySelectorAll('.history-item').forEach(el => {
        el.classList.toggle('active', el.dataset.sid === sid);
      });

    } catch(e) { console.error('loadSession error', e); }
  }

  function startNewChat() {
    currentSessionId = null;
    chatEl.innerHTML = '';
    if (emptyEl) {
      chatEl.appendChild(emptyEl);
      emptyEl.style.display = '';
    }
    history.length = 0;
    attachedFiles.length = 0;
    previewArea.innerHTML = '';
    document.querySelectorAll('.history-item').forEach(el => el.classList.remove('active'));
    inputEl.focus();
  }

  newChatBtn.addEventListener('click', startNewChat);

  async function ensureSession() {
    if (currentSessionId) return currentSessionId;
    const res = await fetch('/api/sessions/new', { method: 'POST' });
    const data = await res.json();
    currentSessionId = data.id;
    return currentSessionId;
  }

  async function saveCurrentSession(assistantContent) {
    if (!currentSessionId) return;
    // Generate title from first user message if still "New Chat"
    const firstUser = history.find(m => m.role === 'user');
    let title = 'New Chat';
    if (firstUser) {
      const raw = typeof firstUser.content === 'string' ? firstUser.content : JSON.stringify(firstUser.content);
      title = raw.replace(/\\n/g, ' ').substring(0, 50).trim() || 'New Chat';
    }
    await fetch('/api/sessions/' + currentSessionId + '/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages: history,
        title,
        model_id: selectedModelId || null
      })
    });
    loadSessionList();
  }

"""

# Insert the session JS right after <script> tag
insert_pos = idx + len(script_marker)
content = content[:insert_pos] + session_js + content[insert_pos:]

with open('templates/index.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("SUCCESS: session JS injected")
print(f"New file size: {len(content)} bytes")
