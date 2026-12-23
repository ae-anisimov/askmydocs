// API types; keep in sync with backend/app/schemas.py.

export type DocumentStatus = 'processing' | 'ready' | 'error'

// Not `Document`: that name is taken by the DOM.
export interface DocumentInfo {
  id: number
  title: string
  kind: 'pdf' | 'text'
  size_bytes: number
  status: DocumentStatus
  error: string | null
  created_at: string
}

/**
 * Where a fragment given to the LLM comes from; `[number]` in the answer
 * cites it.
 */
export interface Source {
  number: number
  document_id: number
  title: string
  page: number | null
}

/** Events of the answer stream, with the SSE event name as `type`. */
export type ChatEvent =
  | { type: 'sources'; sources: Source[] }
  | { type: 'delta'; text: string }
  | { type: 'done' }
  | { type: 'error'; message: string }
