# Architecture: decisions and pitfalls

Only what the code does not show by itself.

## Decisions

- **SQLite + sqlite-vec**, not Chroma/pgvector/FAISS: one file, no
  server, plain SQL and transactions; brute-force search is fast enough
  at this scale.
- **Raw sync `sqlite3`**, no ORM, no `aiosqlite`: ORMs don't know `vec0`
  tables; an embedded DB has no network wait, so async gives nothing.
- **Gemini** for LLM and embeddings: free tier, one key. Hidden behind
  Protocols so another provider can be added.
- **Chunks never cross page boundaries**, so every citation has exactly
  one page.
- **Backend numbers the context `[1]..[k]`** and builds the sources
  list itself; the LLM only places the markers.
- **SSE** for chat answers; `sources` are sent before the text because
  they are known right after retrieval. They are all fragments given to
  the LLM; the client shows the ones cited in the answer.
- **Sources link to the original file** at the cited page
  (`/documents/{id}/file#page=N`) instead of showing the fragment: text
  extracted from a PDF has no layout and reads badly.
- **Each question is independent**: no chat history is sent, so
  follow-ups like "tell me more" are not understood.
- **`BackgroundTasks`** for indexing, no task queue.
- **Files are only PDFs**; plain text is pasted, not uploaded, and
  stored as a `.txt` file, so both kinds go through the same pipeline.
- **Duplicate PDFs** are found by SHA-256 of the content: the existing
  document is returned, a failed one is indexed again. Pasted text is
  not checked.
- **No migrations**: tables are created with `IF NOT EXISTS`; after a
  schema change delete `app.db` and add the documents again.
- **Vite proxies `/api`** to the backend and strips the prefix: the
  browser sees one origin, so the backend has no CORS setup.
- **Docker Compose** for running and testing; runtime data lives
  outside the repo in `~/.cache/askmydocs` (bind mount), except logs:
  they are in `logs/` of the repo to be at hand.

## Pitfalls

- PDF text comes from `pypdfium2`, not `pypdf`: the latter loses spaces
  in justified lines and glues whole sentences together. PDFium is not
  thread-safe, so extraction runs under a lock.
- The python.org macOS build of Python has no SQLite extension loading
  (`enable_load_extension` is missing), so sqlite-vec cannot load on
  the host. Run the backend and tests only in Docker.
- The vector dimension is fixed in the `vec0` schema. Changing the
  embedding model requires re-indexing (`documents.embed_model`).
- `gemini-embedding-2` merges a plain list of strings into one vector:
  wrap each text in its own `Content`. It has no `task_type`; the role
  (document / query) is a text prefix.
- Document ids are `AUTOINCREMENT`: SQLite otherwise reuses the id of a
  deleted document, and its late indexing task would write into a new
  one.
- `vec0` virtual tables ignore `ON DELETE CASCADE`: delete a document's
  vectors explicitly, in the same transaction.
- Indexing writes chunks and vectors in one transaction: a document is
  either fully indexed or has none. Embedding calls stay outside it, so
  the write lock is not held during network waits.
- There is no separate cancel: deleting a document stops its indexing,
  which checks between embedding batches that the row still exists.
- Background tasks die with the server: on startup, documents left in
  `processing` are marked `error`.
- The Gemini free tier allows 100 embedded texts per minute and 1000 per
  day; every text of a batch and every question count. One `RateLimiter`
  per process paces indexing. We handle 429 ourselves: a per-minute limit
  is waited out, a daily one fails at once. The SDK retries 5xx.
- `EventSource` supports only GET, so the frontend reads the SSE stream
  with `fetch`. Citation markers can be split across chunks (`[` + `2]`):
  render the accumulated text, not each piece.
- Answers are untrusted: a document can carry instructions for the LLM.
  The chat shows no raw HTML and no images, because an image URL is
  requested at once and could carry data to someone's server.
- `[n]` is replaced in the parsed Markdown tree, not in the source text:
  `items[1]` in code is not a citation.
- All chat errors go as an `error` event: the HTTP 200 is already sent.
- Document files are saved as `uploads/{id}.pdf` / `uploads/{id}.txt`
  in the data dir, never under the user-supplied name.
- A PDF is recognized by its `%PDF-` header: the extension and
  Content-Type come from the client.
- Starlette receives the whole upload before the endpoint runs; the
  size limit stops saving, not receiving.
