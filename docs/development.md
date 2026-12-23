# Development

## Environment

- Everything runs in Docker Compose; tests run inside the container.
- Python 3.13; pinned dependencies in `backend/requirements.txt` and
  `backend/requirements-dev.txt` (tests).
- Node 24; pinned dependencies in `frontend/package.json` and
  `package-lock.json`. The container has its own `node_modules`; run
  `npm ci` in `frontend/` on the host only for the editor.
- All runtime files (DB, uploads, anything the app creates) live in one
  data dir: `ASKMYDOCS_DATA_DIR` on the host (default
  `~/.cache/askmydocs`), mounted as `/data` in the container. Code gets
  the path only from `Settings.data_dir`.
- Logs: `logs/app.log` in the repo root (git-ignored, rotated) and
  `docker compose logs`.
- Secrets and local overrides go in `.env` in the repo root (optional,
  never committed). Variables:
  - `ASKMYDOCS_DATA_DIR` — host data dir, absolute path; default
    `~/.cache/askmydocs`.
  - `ASKMYDOCS_MAX_DOCUMENT_MB` — size limit of one document (PDF or
    pasted text); default 20.
  - `GEMINI_API_KEY` — required for indexing and chat; without it the app
    starts, but both report an error. Keys: https://aistudio.google.com/apikey
  - `ASKMYDOCS_OFFLINE` — `true` runs without Gemini: fake providers and
    a separate database in `offline/` of the data dir. Use it for UI work
    to save the quota. A question with `/error` fails mid-answer, with
    `/empty` gets a refusal.
  - `ASKMYDOCS_CHAT_MODEL` — model that writes answers; default
    `gemini-3.5-flash-lite`.
  - `ASKMYDOCS_EMBED_MODEL`, `ASKMYDOCS_EMBED_DIMENSION` — default
    `gemini-embedding-2`, 768. Changing either requires a new `app.db`.
  - `ASKMYDOCS_EMBED_TEXTS_PER_MINUTE` — indexing speed; default 80, the
    free tier allows 100. Raise it on a paid tier.
- Tests leave nothing in the repo: temp data in pytest's `tmp_path`,
  pytest cache in `/tmp` of the container.

## Commands

```bash
docker compose up --build                         # both, live reload
docker compose run --rm backend python -m pytest  # backend tests
docker compose exec frontend npm run check        # frontend types
docker compose exec frontend npm test             # frontend tests
```

App: http://localhost:5173, Swagger UI: http://localhost:8000/docs.
After changing dependencies rebuild with `docker compose up --build -V`:
without `-V` the frontend keeps the old `node_modules` volume.

## Conventions

- Max line length 80.
- Type hints on every function signature.
- Google-style docstrings on public modules, classes and functions.
- Comments in English, explaining *why*, not *what*.
- Layers: `routes -> services -> rag | store | providers`. SQL only in
  `store.py`, provider SDKs only in `providers/`, `rag/` has no I/O.
- A Protocol only where a second implementation exists (`providers/`).
- DB access is sync `sqlite3`: DB endpoints are plain `def`; inside
  `async def` use `run_in_threadpool`.
- Tests (pytest) never call real APIs: use the fake provider.
- Logs: `logging.getLogger(__name__)`, `%s` arguments, ids only; never
  log document text, titles, questions or keys.
- Frontend: components only render, state lives in `use*` hooks, requests
  only in `src/api/`. Styles are CSS Modules next to the component,
  colors are variables from `src/index.css`.
- Frontend tests (Vitest) cover only parsing: the SSE stream and
  citations. They lie next to the code as `*.test.ts`.
- Changing a decision from `architecture.md` updates that file.

## Branches and releases

- `develop` is the default branch, `main` holds releases. Work is done on
  `feature/*` branches and merged into `develop` through a pull request
  with **squash**. CI runs on every pull request into `develop` and every
  push to it.
- Notable changes go to `[Unreleased]` in `CHANGELOG.md`.
- The README screenshots are taken by hand: 1280 px wide, light and dark.

To release version X.Y.Z:

1. In `CHANGELOG.md` rename `[Unreleased]` to `[X.Y.Z] - YYYY-MM-DD` and
   start a new empty `[Unreleased]` above it; merge into `develop`.
2. Open a pull request from `develop` into `main` and merge it with a
   **merge commit**. Squash or rebase would give `main` commits that
   `develop` does not have, and the branches would diverge.
3. Tag the merge commit. The release workflow tests it and publishes the
   GitHub release with the notes from the changelog:

   ```bash
   git fetch origin
   git tag -a vX.Y.Z origin/main -m vX.Y.Z
   git push origin vX.Y.Z
   ```
