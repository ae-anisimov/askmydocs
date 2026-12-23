# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-23

First release.

### Added

- Upload PDF files by drag and drop, or paste text; duplicate files are
  recognized by content
- Document list with statuses; deleting a document also stops its
  processing
- Chat with streamed answers based only on the documents, with citations
  that open the original file at the cited page
- Semantic search with Gemini embeddings and SQLite (sqlite-vec)
- Offline mode with fake providers for development without an API key
- Light and dark theme
