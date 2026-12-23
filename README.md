# AI Research Agent

A web application that helps research a topic: it gathers sources, works with documents, and presents results with the supporting evidence.

## Features

- Research workspace with progress and source views
- Follow-up questions on research results
- Comparison of topics
- Document library with retrieval (RAG)
- Research history and settings pages

## Tech stack

- **Backend:** Python
- **Frontend:** React with Vite
- **Services:** Groq (language model), Tavily (web search)
- **Testing:** pytest and Playwright

## Project structure

```
backend/          API, agents, RAG, services and tools
research_agent/   Core research, evidence and grounding logic
frontend/         React user interface
scripts/          Helper scripts
tests/            Python tests
docs/             Design notes, testing notes and screenshots
```

## Setup

You need Python, Node.js, a Groq API key and a Tavily API key.

```powershell
git clone https://github.com/elwishkharat399-maker/AI-Research-Agent.git
cd AI-Research-Agent

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env_.example .env
```

Open `.env` and add your API keys.

## Run

```powershell
cd frontend
npm install
cd ..
python run.py
```

## Tests

```powershell
pytest
```

## Screenshots

![Workspace](docs/screenshots/workspace-desktop.png)

![Research results](docs/screenshots/research-results.png)
