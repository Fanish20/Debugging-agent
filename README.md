# 🤖 Autonomous Debugging Agent

An AI-powered multi-agent system for automated code debugging using Ollama (Llama 3.1).

## Setup

### 1. Install Ollama & pull the model
```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.1
```

### 2. Install Python dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 3. Run the backend
```bash
cd backend
uvicorn main:app --reload --port 8000
```

### 4. Open the frontend
Open `frontend/index.html` directly in your browser.
Or serve it:
```bash
cd frontend
python -m http.server 3000
# Visit http://localhost:3000
```

## Usage
1. Paste Python code into the editor
2. Click "Analyze & Debug" (or Ctrl+Enter)
3. View bugs, explanations, and fixed code

## Roadmap
- Week 1: Basic LLM analysis pipeline ✅
- Week 2: LangGraph multi-agent orchestration
- Week 3: Docker sandbox execution
- Week 4: Fix validation loop
- Week 5+: GitHub repo support, multi-language