import re

with open('templates/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Find nav block boundaries
nav_start = content.find('    <nav class="nav-menu">')
nav_end = content.find('    </nav>', nav_start) + len('    </nav>')

if nav_start == -1:
    print("ERROR: nav start not found")
    exit(1)

print(f"Found nav from {nav_start} to {nav_end}")

new_nav = """    <nav class="nav-menu">
      <a href="#" class="nav-item active">
        <svg viewBox="0 0 24 24"><path d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"></path></svg>
        AI Chat
      </a>
    </nav>

    <div class="nav-section-label">Chat History</div>
    <button class="new-chat-btn" id="new-chat-btn">
      <svg viewBox="0 0 24 24" style="width:14px;height:14px;"><path d="M12 4v16m8-8H4"></path></svg>
      New Chat
    </button>
    <div class="history-list" id="history-list">
      <div class="history-empty">No chats yet</div>
    </div>"""

content = content[:nav_start] + new_nav + content[nav_end:]

with open('templates/index.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("SUCCESS: nav replaced")
print(f"New file size: {len(content)} bytes")
