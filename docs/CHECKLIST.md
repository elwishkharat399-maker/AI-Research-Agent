# Requirements traceability

| Official PDF requirement | Implementation | Status |
|---|---|---|
| AI Research Agent title, fixed topic | App and documentation retain title | Implemented |
| User-provided research topic | Topic form and validation | Implemented |
| Large Language Models | Ollama / OpenAI-compatible adapter | Implemented; live acceptance needs configured service |
| Autonomous planning | LLM objective and queries; bounded orchestration | Implemented |
| External tools and web search | Tavily HTTP adapter, extracted text, configurable depth budgets | Implemented; live acceptance needs key |
| Analyze multiple information sources | Deduplication, minimum two web sources, per-source analysis | Implemented |
| Summarize key findings | Grounded synthesis prompt | Implemented |
| Well-structured report | Six requested report headings plus references | Implemented; model instruction compliance requires review |
| References | Stable source IDs, URL/PDF page registry, ID validation | Implemented |
| Upload PDF documents | Multi-upload, text extraction, page-level attribution | Implemented for text PDFs |
| Follow-up questions and context-aware responses | TF-IDF retrieval, topic, recent chat, source excerpts | Implemented |
| Reasoning and information retrieval | Evidence analysis/comparison, visible action log, retrieval | Implemented |
| Interactive user-friendly interface | React report/activity/source views, chat, status and errors; Streamlit fallback retained | Implemented |

## Administrative requirements from pages 1–3

The provided form contains exactly four students and four distinct enrollment numbers. Keep the submitted group composition and AI Research Agent title unchanged. Correct names and enrollment numbers, member agreement, topic uniqueness across groups, submission completeness, and final faculty allocation must be verified through the college process. This application does not submit the form, confirm faculty approval or enforce topic allocation across groups. Personal student details are not duplicated into the application because they are not necessary for its functionality.

## Additional user-requested deliverables

Requirements analysis, architecture, technology stack, folder structure, workflow and implementation plan: `DESIGN.md`. Complete code and automated tests: included. Local setup and demonstration: `README.md`. Testing boundaries and manual acceptance: `TESTING.md`.

## Full-stack migration requirements

| Requested capability | Implemented |
|---|---|
| React + Vite + Tailwind + Lucide | Yes |
| FastAPI REST and local CORS | Yes |
| Reuse original agent and provider configuration | Yes |
| Responsive dark/light workspace | Yes |
| Research history / saved reports | SQLite persistence and bookmarks |
| Real progress | Stored backend callbacks polled by React |
| Quick / Deep / Comprehensive | Actual query/source budgets |
| Source preferences | Tavily domain restrictions |
| PDF evidence and chat | Original extraction/retrieval through API |
| Markdown / JSON export | API downloads |
| PDF export | Browser print / Save as PDF |
| Original Streamlit app and tests | App unchanged; test path made independent of working directory |
| API and browser tests | Added and executed |
