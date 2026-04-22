with open('templates/index.html', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Hook ensureSession() into the send() function - right before showTyping()
old_show = "    addMessage('user', displayText);\n    history.push({ role: 'user', content: fullMessage });\n\n    showTyping();"
new_show = "    addMessage('user', displayText);\n    history.push({ role: 'user', content: fullMessage });\n\n    await ensureSession();\n    showTyping();"

if old_show in content:
    content = content.replace(old_show, new_show)
    print("PATCHED: ensureSession() added to send()")
else:
    print("NOT FOUND: ensureSession patch target")

# 2. Hook saveCurrentSession() after assistant content done (at end of 'done' chunk handler)
old_done = "            history.push({ role: 'assistant', content: fullContent });\n          }"
new_done = "            history.push({ role: 'assistant', content: fullContent });\n            await saveCurrentSession(fullContent);\n          }"

if old_done in content:
    content = content.replace(old_done, new_done)
    print("PATCHED: saveCurrentSession() added after done")
else:
    print("NOT FOUND: saveCurrentSession patch target")

# 3. Call loadSessionList() on page load
old_load = "  /* Load models on page load */\n  loadModels();"
new_load = "  /* Load models on page load */\n  loadModels();\n  loadSessionList();"

if old_load in content:
    content = content.replace(old_load, new_load)
    print("PATCHED: loadSessionList() called on load")
else:
    print("NOT FOUND: loadSessionList on-load patch target")

with open('templates/index.html', 'w', encoding='utf-8') as f:
    f.write(content)

print(f"Done. File size: {len(content)} bytes")
