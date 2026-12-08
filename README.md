# Deep Reason — Basic Chatbot Foundation

Foundation stage for **Deep Reason: An Autonomous Multi-AI System for System-2 Decision-Making via Monte Carlo Tree Search**.

This stage provides a clean ChatGPT-inspired web application connected to real LLM APIs through a modular Python (FastAPI) backend and React + Vite frontend.

## Features Implemented

- **Minimal Chat UI**: Left sidebar with session chat history, **+ New Chat**, **Settings**, Enter-to-send composer, and loading/error states.
- **Modular LLM Providers**: Supports **Google Gemini**, **OpenAI**, **Grok (xAI)**, **NVIDIA NIM**, **Groq**, **OpenRouter**, **Custom (OpenAI-Compatible)**, and local **Ollama**.
- **Live Model Discovery**: **Fetch Models** button in Settings queries the selected provider with your API key and disables non-chat models (TTS, Whisper, embeddings, safety guards) in the dropdown.
- **Image & File Attachments**: Upload images, PDFs (`pypdf` text extraction / Gemini native PDF), and text/code files in chat.
- **Image Generation Mode**: Toggle between **Chat**, **3 Agents**, and **Image** in the composer (Gemini & OpenAI image models).
- **3-Agent Simultaneous Mode**: Run 3 independently configurable agents (custom name, provider, model, system prompt, and optional API key override) concurrently via `asyncio.gather` and view all 3 answers side by side.
- **Extensible Agent Registry**: Ready for future `GeneratorAgent`, `EvaluatorAgent`, and the MCTS reasoning engine.

## Architecture

```text
[React + Vite UI]  --->  /api/* (Vite Proxy)  --->  [FastAPI Backend]
                                                          |
                                                          v
                                                    [Agent Layer]
                                               (ChatbotAgent / 3-Agent Slots)
                                                          |
                                                          v
                                                  [LLM Factory Layer]
                                      (Gemini / OpenAI-Compatible / Ollama)
```

## Prerequisites

1. **Python 3.11+** (with `pip`)
2. **Node.js 18+** (with `npm`)

## Running the Project

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Optional: copy `backend/.env.example` to `backend/.env` to preload startup defaults. Never commit `.env` files with real API keys.

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser, open **Settings** in the sidebar, pick a provider, enter your API key (unless using local Ollama), click **Fetch Models** to select a model, and click **Save Configuration**.
