# Ask My Docs

RAG web app: the user uploads PDF files or pastes text and asks
questions in a chat; answers are based only on these documents and
cite sources as `[n]` (document + page).

Stack: Python 3.13, FastAPI, SQLite + sqlite-vec, Google Gemini (LLM +
embeddings); React + TypeScript (Vite).

Before writing code read:

- `docs/development.md` — environment, commands, conventions.
- `docs/architecture.md` — decisions and pitfalls not visible in code.
