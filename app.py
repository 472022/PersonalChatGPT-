from flask import Flask, render_template, request, Response, stream_with_context, jsonify
from openai import OpenAI
import requests
import json
import os
import tempfile
import base64
import mimetypes
import sqlite3
import uuid
from datetime import datetime

app = Flask(__name__)

UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), "clawmart_uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# ── Config file for models & API keys ──
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models_config.json")

# ── SQLite DB for chat memory ──
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_memory.db")


def get_db():
    """Get a SQLite connection with row factory."""
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist."""
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL DEFAULT 'New Chat',
                model_id TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            )
        """)
        conn.commit()


init_db()

DEFAULT_CONFIG = {
    "selected_model": "nvidia-glm4",
    "models": [
        {
            "id": "nvidia-glm4",
            "name": "GLM 4.7 (NVIDIA)",
            "provider": "NVIDIA",
            "type": "text",
            "base_url": "https://integrate.api.nvidia.com/v1",
            "api_key": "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",
            "model_id": "z-ai/glm4.7",
            "max_tokens": 16384,
            "extra_body": {"chat_template_kwargs": {"enable_thinking": True, "clear_thinking": False}}
        },
        {
            "id": "flux-2-klein",
            "name": "Flux.2 Klein (Image Gen)",
            "provider": "NVIDIA",
            "type": "image",
            "base_url": "https://ai.api.nvidia.com/v1/genai/black-forest-labs/flux.2-klein-4b",
            "api_key": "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",
            "model_id": "flux.2-klein-4b",
            "max_tokens": 0,
            "extra_body": {}
        },
        {
            "id": "moonshot-kimi",
            "name": "Kimi 2.5 (Vision)",
            "provider": "Moonshot",
            "type": "text",
            "base_url": "https://integrate.api.nvidia.com/v1",
            "api_key": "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",
            "model_id": "moonshotai/kimi-k2.5",
            "max_tokens": 16384,
            "extra_body": {"chat_template_kwargs": {"thinking": True}}
        },
        {
            "id": "nemotron-nano",
            "name": "Nemotron Nano 12B VL (Video & Vision)",
            "provider": "NVIDIA",
            "type": "text",
            "base_url": "https://integrate.api.nvidia.com/v1",
            "api_key": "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",
            "model_id": "nvidia/nemotron-nano-12b-v2-vl",
            "max_tokens": 4096,
            "extra_body": {}
        },
        {
            "id": "gemma-4-31b-it",
            "name": "Gemma 4 31B IT",
            "provider": "Google",
            "type": "text",
            "base_url": "https://integrate.api.nvidia.com/v1",
            "api_key": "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",
            "model_id": "google/gemma-4-31b-it",
            "max_tokens": 16384,
            "temperature": 1.0,
            "top_p": 0.95,
            "extra_body": {"chat_template_kwargs": {"enable_thinking": True}}
        }
    ]
}

SYSTEM_PROMPT = {"role": "system", "content": "You are a helpful assistant. Always respond in English."}


def load_config():
    """Load models config from JSON file, creating defaults if missing."""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    save_config(DEFAULT_CONFIG)
    return DEFAULT_CONFIG.copy()


def save_config(config):
    """Save models config to JSON file."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def get_model_by_id(model_id):
    """Find a model entry by its ID."""
    config = load_config()
    for m in config.get("models", []):
        if m["id"] == model_id:
            return m
    return None


def build_client(model_entry):
    """Create an OpenAI client from a model config entry."""
    return OpenAI(
        base_url=model_entry["base_url"],
        api_key=model_entry["api_key"]
    )


# Text-based extensions we can read directly
TEXT_EXTENSIONS = {
    ".txt", ".csv", ".py", ".js", ".ts", ".json", ".md", ".html", ".css",
    ".xml", ".yaml", ".yml", ".log", ".ini", ".cfg", ".toml", ".env",
    ".sh", ".bat", ".sql", ".java", ".c", ".cpp", ".h", ".go", ".rs",
    ".rb", ".php", ".r", ".swift", ".kt", ".scala", ".dart", ".lua",
}

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}

def extract_text(filepath, filename):
    """Extract text content from a file based on its extension."""
    ext = os.path.splitext(filename)[1].lower()

    # Plain text files
    if ext in TEXT_EXTENSIONS:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

    # PDF files
    if ext == ".pdf":
        try:
            import PyPDF2
            text = ""
            with open(filepath, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    text += page.extract_text() or ""
            return text
        except ImportError:
            return "[PDF support requires PyPDF2. Install with: pip install PyPDF2]"

    # DOCX files
    if ext == ".docx":
        try:
            import docx
            doc = docx.Document(filepath)
            return "\n".join(p.text for p in doc.paragraphs)
        except ImportError:
            return "[DOCX support requires python-docx. Install with: pip install python-docx]"

    # XLSX files
    if ext == ".xlsx":
        try:
            import openpyxl
            wb = openpyxl.load_workbook(filepath, read_only=True)
            text = ""
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                text += f"--- Sheet: {sheet} ---\n"
                for row in ws.iter_rows(values_only=True):
                    text += "\t".join(str(cell) if cell is not None else "" for cell in row) + "\n"
            return text
        except ImportError:
            return "[XLSX support requires openpyxl. Install with: pip install openpyxl]"

    # Fallback: try reading as text
    try:
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception:
        return f"[Could not read file: {filename}]"


# ── Routes ──

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    """Handle file uploads and return extracted text or base64 media."""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    filename = file.filename
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)

    ext = os.path.splitext(filename)[1].lower()

    if ext in IMAGE_EXTENSIONS or ext in VIDEO_EXTENSIONS:
        try:
            mime_type = mimetypes.guess_type(filename)[0]
            if not mime_type:
                mime_type = "image/jpeg" if ext in IMAGE_EXTENSIONS else "video/mp4"
                
            with open(filepath, "rb") as f:
                encoded = base64.b64encode(f.read()).decode("utf-8")
            data_uri = f"data:{mime_type};base64,{encoded}"
            
            try:
                os.remove(filepath)
            except OSError:
                pass
                
            return jsonify({
                "filename": filename,
                "is_image": ext in IMAGE_EXTENSIONS,
                "is_video": ext in VIDEO_EXTENSIONS,
                "content": data_uri,
                "size": len(encoded)
            })
        except Exception as e:
            return jsonify({"error": f"Failed to process media: {str(e)}"}), 500

    # Handle text/document extraction
    try:
        content = extract_text(filepath, filename)
        max_chars = 50000
        truncated = len(content) > max_chars
        if truncated:
            content = content[:max_chars] + "\n\n... [Content truncated at 50,000 characters]"
    except Exception as e:
        content = f"[Error reading file: {str(e)}]"
        truncated = False
    finally:
        try:
            os.remove(filepath)
        except OSError:
            pass

    return jsonify({
        "filename": filename,
        "is_image": False,
        "is_video": False,
        "content": content,
        "truncated": truncated,
        "size": len(content),
    })


# ── Model Config API ──

@app.route("/api/models", methods=["GET"])
def get_models():
    """Return all configured models and the currently selected one."""
    config = load_config()
    safe_models = []
    for m in config.get("models", []):
        safe = dict(m)
        key = safe.get("api_key", "")
        if len(key) > 8:
            safe["api_key_masked"] = key[:4] + "..." + key[-4:]
        else:
            safe["api_key_masked"] = "****"
        del safe["api_key"]
        safe_models.append(safe)
    return jsonify({
        "selected_model": config.get("selected_model", ""),
        "models": safe_models
    })


@app.route("/api/models/select", methods=["POST"])
def select_model():
    data = request.get_json()
    model_id = data.get("model_id", "")
    config = load_config()

    found = any(m["id"] == model_id for m in config.get("models", []))
    if not found:
        return jsonify({"error": "Model not found"}), 404

    config["selected_model"] = model_id
    save_config(config)
    return jsonify({"success": True, "selected_model": model_id})


@app.route("/api/models/add", methods=["POST"])
def add_model():
    data = request.get_json()
    required = ["name", "base_url", "api_key", "model_id"]
    for field in required:
        if not data.get(field, "").strip():
            return jsonify({"error": f"Missing required field: {field}"}), 400

    model_entry = {
        "id": data.get("id", data["name"].lower().replace(" ", "-").replace("/", "-")),
        "name": data["name"],
        "provider": data.get("provider", "Custom"),
        "type": data.get("type", "text"),
        "base_url": data["base_url"].rstrip("/"),
        "api_key": data["api_key"],
        "model_id": data["model_id"],
        "max_tokens": int(data.get("max_tokens", 4096)),
        "extra_body": data.get("extra_body", {})
    }

    config = load_config()
    existing_ids = {m["id"] for m in config["models"]}
    if model_entry["id"] in existing_ids:
        base = model_entry["id"]
        i = 2
        while f"{base}-{i}" in existing_ids:
            i += 1
        model_entry["id"] = f"{base}-{i}"

    config["models"].append(model_entry)
    save_config(config)
    return jsonify({"success": True, "model": {"id": model_entry["id"], "name": model_entry["name"]}})


@app.route("/api/models/delete", methods=["POST"])
def delete_model():
    data = request.get_json()
    model_id = data.get("model_id", "")
    config = load_config()
    config["models"] = [m for m in config["models"] if m["id"] != model_id]
    if config["selected_model"] == model_id:
        config["selected_model"] = config["models"][0]["id"] if config["models"] else ""
    save_config(config)
    return jsonify({"success": True})


# ── Chat Memory API ──

@app.route("/api/sessions", methods=["GET"])
def list_sessions():
    """Return all sessions ordered by most recently updated."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, title, model_id, created_at, updated_at FROM sessions ORDER BY updated_at DESC"
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/sessions/new", methods=["POST"])
def new_session():
    """Create a new empty session."""
    session_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO sessions (id, title, model_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (session_id, "New Chat", None, now, now)
        )
        conn.commit()
    return jsonify({"id": session_id, "title": "New Chat", "created_at": now, "updated_at": now})


@app.route("/api/sessions/<session_id>", methods=["GET"])
def get_session(session_id):
    """Return a session and its full message history."""
    with get_db() as conn:
        session = conn.execute(
            "SELECT id, title, model_id, created_at, updated_at FROM sessions WHERE id = ?",
            (session_id,)
        ).fetchone()
        if not session:
            return jsonify({"error": "Session not found"}), 404
        messages = conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id ASC",
            (session_id,)
        ).fetchall()
    return jsonify({
        "session": dict(session),
        "messages": [dict(m) for m in messages]
    })


@app.route("/api/sessions/<session_id>/save", methods=["POST"])
def save_session(session_id):
    """Upsert a session's messages and metadata."""
    data = request.get_json()
    messages = data.get("messages", [])
    title = data.get("title", "New Chat")
    model_id = data.get("model_id", None)
    now = datetime.utcnow().isoformat()

    with get_db() as conn:
        exists = conn.execute("SELECT id FROM sessions WHERE id = ?", (session_id,)).fetchone()
        if exists:
            conn.execute(
                "UPDATE sessions SET title = ?, model_id = ?, updated_at = ? WHERE id = ?",
                (title, model_id, now, session_id)
            )
        else:
            conn.execute(
                "INSERT INTO sessions (id, title, model_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                (session_id, title, model_id, now, now)
            )
        # Replace all messages for this session
        conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        for msg in messages:
            conn.execute(
                "INSERT INTO messages (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (session_id, msg["role"], msg["content"] if isinstance(msg["content"], str) else json.dumps(msg["content"]), now)
            )
        conn.commit()
    return jsonify({"success": True, "id": session_id})


@app.route("/api/sessions/<session_id>", methods=["DELETE"])
def delete_session(session_id):
    """Delete a session and all its messages."""
    with get_db() as conn:
        conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        conn.commit()
    return jsonify({"success": True})


@app.route("/api/sessions/<session_id>/rename", methods=["POST"])
def rename_session(session_id):
    """Rename a session."""
    data = request.get_json()
    title = data.get("title", "Untitled").strip() or "Untitled"
    now = datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
            (title, now, session_id)
        )
        conn.commit()
    return jsonify({"success": True})


# ── Chat ──

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    history = data.get("history", [])
    message = data.get("message", "").strip()
    media = data.get("media", [])
    model_id = data.get("model_id", None)

    if not message and not media:
        return Response("", status=400)

    config = load_config()
    target_id = model_id or config.get("selected_model", "")
    model_entry = get_model_by_id(target_id)

    if not model_entry:
        if config.get("models"):
            model_entry = config["models"][0]
        else:
            return Response(json.dumps({"type": "content", "content": "No models configured."}) + "\n" +
                          json.dumps({"type": "done"}) + "\n", mimetype="application/x-ndjson")

    # -- Image Gen Model --
    if model_entry.get("type") == "image":
        def generate_image():
            try:
                headers = {
                    "Authorization": f"Bearer {model_entry['api_key']}",
                    "Accept": "application/json",
                }
                prompt = message
                if "--- File:" in message:
                    parts = message.split("--- End of", 1)
                    if len(parts) > 1:
                        prompt = parts[1].split("---\n\n", 1)[-1].strip()

                payload = {
                    "prompt": prompt,
                    "width": 1024,
                    "height": 1024,
                    "seed": 0,
                    "steps": 4
                }
                yield json.dumps({"type": "content", "content": "Generating image... Please wait."}) + "\n"
                response = requests.post(model_entry["base_url"], headers=headers, json=payload)
                response.raise_for_status()
                res_json = response.json()
                if "artifacts" in res_json and len(res_json["artifacts"]) > 0:
                    b64_image = res_json["artifacts"][0]["base64"]
                    markdown_img = f"\n\n![Generated Image](data:image/jpeg;base64,{b64_image})"
                    yield json.dumps({"type": "content", "content": markdown_img}) + "\n"
                else:
                    yield json.dumps({"type": "content", "content": "\n\nError: No image returned from API."}) + "\n"
            except Exception as e:
                yield json.dumps({"type": "content", "content": f"\n\n**Image Generation Error:** {str(e)}"}) + "\n"
            yield json.dumps({"type": "done"}) + "\n"
        return Response(stream_with_context(generate_image()), mimetype="application/x-ndjson")

    # -- Text/Vision/Video Model --
    client = build_client(model_entry)
    
    if media:
        content_array = [{"type": "text", "text": message}]
        for m in media:
            if m["type"] == "image":
                content_array.append({"type": "image_url", "image_url": {"url": m["data"]}})
            elif m["type"] == "video":
                content_array.append({"type": "video_url", "video_url": {"url": m["data"]}})
        user_message = {"role": "user", "content": content_array}
    else:
        user_message = {"role": "user", "content": message}

    messages = [SYSTEM_PROMPT] + history + [user_message]

    def generate_text():
        try:
            kwargs = {
                "model": model_entry["model_id"],
                "messages": messages,
                "temperature": model_entry.get("temperature", 1),
                "top_p": model_entry.get("top_p", 1),
                "max_tokens": model_entry.get("max_tokens", 4096),
                "stream": True,
            }
            extra = model_entry.get("extra_body")
            if extra:
                kwargs["extra_body"] = extra

            completion = client.chat.completions.create(**kwargs)
            for chunk in completion:
                if not getattr(chunk, "choices", None):
                    continue
                if len(chunk.choices) == 0 or getattr(chunk.choices[0], "delta", None) is None:
                    continue
                delta = chunk.choices[0].delta
                reasoning = getattr(delta, "reasoning_content", None)
                if reasoning:
                    yield json.dumps({"type": "reasoning", "content": reasoning}) + "\n"
                if getattr(delta, "content", None) is not None:
                    yield json.dumps({"type": "content", "content": delta.content}) + "\n"
        except Exception as e:
            yield json.dumps({"type": "content", "content": f"\n\n**Error:** {str(e)}"}) + "\n"
        yield json.dumps({"type": "done"}) + "\n"

    return Response(stream_with_context(generate_text()), mimetype="application/x-ndjson")


if __name__ == "__main__":
    app.run(debug=True, port=5000)
