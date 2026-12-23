# Ask My Docs

[![CI](https://github.com/ae-anisimov/askmydocs/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/ae-anisimov/askmydocs/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/ae-anisimov/askmydocs)](https://github.com/ae-anisimov/askmydocs/releases)
[![MIT License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Upload PDF files or paste text and ask questions about them in a chat.
Answers are based only on your documents and point to the sources
they came from. If the documents don't contain the answer, the app
says so instead of making one up.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/chat-dark.png">
  <img alt="Documents on the left, a chat answer with citations and links to pages on the right" src="docs/images/chat-light.png">
</picture>

## Features

- Upload several PDF files at once by drag and drop, or paste text.
- See the status of each document: processing, ready or error.
- Ask questions in a chat and watch the answer being written.
- Click a citation to open the document at the page it comes from.
- Light and dark theme: follows the system until you switch it.
- Delete a document at any moment, even while it is being processed.

## Quick start

You need Docker with the Compose plugin and a Gemini API key, which is
free at [Google AI Studio](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/ae-anisimov/askmydocs.git
cd askmydocs
echo "GEMINI_API_KEY=your-key" > .env
docker compose up --build
```

Open <http://localhost:5173>. Documents and the database are stored in
`~/.cache/askmydocs`.

To look around without a key, put `ASKMYDOCS_OFFLINE=true` in `.env`
instead: the answers will be canned, everything else works.

> [!WARNING]
> The app is made for one person on their own computer: there is no
> login. The text of your documents is sent to Google, and on the free
> tier Google may use it to improve its products, so don't upload
> anything confidential.

## Limitations

- Scanned PDFs without a text layer are not supported.
- Each question is answered on its own: follow-ups like "tell me more"
  are not understood.
- The free tier of Gemini allows about 1000 text fragments and questions
  a day; a 20-page PDF takes about 40.

## How it works

1. Text is extracted from each page and split into overlapping chunks.
2. Gemini turns every chunk into a vector, stored in SQLite with
   [sqlite-vec](https://github.com/asg017/sqlite-vec).
3. For a question, the 8 closest chunks are found and given to Gemini,
   which answers from them and cites their numbers.
4. The answer is streamed to the browser, and the numbers become links
   to the pages.

Built with FastAPI, React, TypeScript and Vite. More in
[docs/architecture.md](docs/architecture.md); to work on the code see
[docs/development.md](docs/development.md).

## License

[MIT](LICENSE)
