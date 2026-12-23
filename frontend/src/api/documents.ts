import { ApiError, request } from './client'
import type { DocumentInfo } from './types'

/** Returns all documents, newest first. */
export async function listDocuments(): Promise<DocumentInfo[]> {
  const response = await request('/documents')
  return response.json()
}

/**
 * Uploads one PDF file.
 *
 * @returns Whether the same file was already stored.
 */
export async function uploadPdf(
  file: File,
  signal: AbortSignal,
): Promise<{ duplicate: boolean }> {
  const body = new FormData()
  body.append('file', file)
  const response = await request('/documents', {
    method: 'POST',
    body,
    signal,
  })
  // 201 is a new document (or a retry of a failed one), 200 an existing
  // one.
  return { duplicate: response.status === 200 }
}

/** Returns the address of the original file, opened at the given page. */
export function documentFileUrl(id: number, page: number | null): string {
  // `#page` is understood by the PDF viewer of the browser.
  const hash = page === null ? '' : `#page=${page}`
  return `/api/documents/${id}/file${hash}`
}

/** Adds pasted text as a document. */
export async function addText(title: string, text: string): Promise<void> {
  await request('/documents/text', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, text }),
  })
}

/** Deletes a document; its indexing stops too. */
export async function deleteDocument(id: number): Promise<void> {
  try {
    await request(`/documents/${id}`, { method: 'DELETE' })
  } catch (error) {
    // Already deleted, for example in another tab.
    if (error instanceof ApiError && error.status === 404) return
    throw error
  }
}
