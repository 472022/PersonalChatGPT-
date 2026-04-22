# 🚀 ClawMart AI Chat (Personal ChatGPT)

Welcome to **ClawMart AI Chat**, a powerful, multi-modal, and highly customizable personal ChatGPT platform built with Python, Flask, and an incredibly sleek modern UI. It’s designed to be your ultimate all-in-one AI hub, supporting an array of different AI models ranging from advanced text reasoning to stunning image and video analysis!

---

## ✨ Key Features

### 🧠 Multi-Model & Multi-Provider Support
Why stick to one AI when you can have an army? ClawMart supports seamless switching between state-of-the-art models via a dynamic JSON-based configuration. Out of the box, it’s configured to work with:
- **Text & Reasoning**: GLM 4.7, Google Gemma 4 31B IT
- **Vision & Video**: Nemotron Nano 12B VL, Moonshot Kimi 2.5
- **Image Generation**: Flux.2 Klein

*Add, edit, or remove models on the fly through the intuitive Model Config API and UI!*

### 💾 Persistent Chat Memory
Never lose a brilliant conversation again. Powered by a local **SQLite Database**, your chat sessions are automatically saved. 
- Create new chats
- Rename sessions for easy tracking
- Scroll through your chat history sidebar
- Resume past conversations where you left off

### 📎 Ultimate Multi-Modal File Extraction
Need an AI to read a 100-page document or analyze an image? Just drag and drop!
- **Documents**: Extracts text from `.pdf`, `.docx`, `.xlsx`, `.csv`, `.txt`, and dozens of code file extensions.
- **Vision & Video**: Upload images (`.jpg`, `.png`, `.webp`, etc.) and videos (`.mp4`, `.webm`) which are securely converted to Base64 and sent to compatible Vision/Video models for analysis.

### 🎨 Beautiful, Modern User Interface
A premium, dark-mode ready, glassmorphic UI built to impress. Features include:
- **Rich Markdown Support**: Perfectly rendered code blocks, tables, lists, and formatted text using `marked.js`.
- **Dynamic Animations**: Smooth transitions, hover effects, and a responsive layout that looks great on any screen.
- **Image Previews & Generation**: Instantly view generated images right in the chat flow with download/share capabilities.
- **Real-time Streaming**: Watch the AI type out its responses (and reasoning!) in real-time.

---

## 🛠️ Architecture & Tech Stack

- **Backend**: Python 3, Flask
- **Database**: SQLite3 (`chat_memory.db`)
- **Frontend**: Vanilla HTML/CSS/JS (no heavy frontend frameworks required!)
- **AI Integrations**: OpenAI Python SDK (used as a unified interface to connect to NVIDIA APIs and other compatible endpoints).
- **Document Parsing**: `PyPDF2`, `python-docx`, `openpyxl`

---

## 🚀 Getting Started

### Prerequisites
Make sure you have Python 3.8+ installed.

### 1. Clone the Repository
```bash
git clone https://github.com/472022/PersonalChatGPT-.git
cd PersonalChatGPT-
```

### 2. Install Dependencies
Create a virtual environment (optional but recommended) and install the necessary Python packages:

```bash
pip install flask openai requests PyPDF2 python-docx openpyxl
```

### 3. Run the Application
Launch the Flask server:
```bash
python app.py
```

### 4. Chat Away!
Open your browser and navigate to `http://127.0.0.1:5000/`. You're all set to experience the ultimate personal AI assistant.

---

## ⚙️ Configuration
Your models and API keys are stored locally in `models_config.json`. The app automatically generates this file on the first run with some default NVIDIA-hosted models. You can easily plug in your own API keys for OpenAI, Anthropic, or local endpoints (like LM Studio or Ollama) by adding them through the UI or directly editing the JSON file.

---

## 🤝 Contributing
Feel free to fork this project, submit pull requests, or open issues if you want to suggest new features or report bugs!

---
*Built with ❤️ for a smarter, more personalized AI experience.*
