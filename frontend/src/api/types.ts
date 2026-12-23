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
