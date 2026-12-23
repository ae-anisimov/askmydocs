import { useCallback, useEffect, useRef, useState } from 'react'

import { toMessage } from '../api/client'
import * as api from '../api/documents'
import type { DocumentInfo } from '../api/types'

const POLL_INTERVAL_MS = 2000

/** A file being sent, or one that did not become a new document. */
export interface Upload {
  id: string
  name: string
  /** Why there is no new document; `null` while the file is sent. */
  message: string | null
  isError: boolean
}

/** Documents and uploads with the actions on them. */
export function useDocuments() {
  // `null` until the first response.
  const [documents, setDocuments] = useState<DocumentInfo[] | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [uploads, setUploads] = useState<Upload[]>([])
  const controllers = useRef(new Map<string, AbortController>())
  const lastRequest = useRef(0)
  const lastApplied = useRef(0)

  const refresh = useCallback(async () => {
    const number = ++lastRequest.current
    // Responses may arrive out of order: an older one must not bring
    // back a deleted document.
    const isStale = () => number < lastApplied.current
    try {
      const list = await api.listDocuments()
      if (isStale()) return
      lastApplied.current = number
      setDocuments(list)
      setLoadError(null)
    } catch (error) {
      if (isStale()) return
      lastApplied.current = number
      setLoadError(toMessage(error))
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  // Poll only while something can change by itself, or until the server
  // is back.
  const shouldPoll =
    loadError !== null ||
    (documents?.some((item) => item.status === 'processing') ?? false)
  useEffect(() => {
    if (!shouldPoll) return
    const timer = setInterval(() => void refresh(), POLL_INTERVAL_MS)
    return () => clearInterval(timer)
  }, [shouldPoll, refresh])

  async function uploadOne(file: File) {
    const id = crypto.randomUUID()
    const controller = new AbortController()
    controllers.current.set(id, controller)
    setUploads((items) => [
      { id, name: file.name, message: null, isError: false },
      ...items,
    ])
    const finish = (message: string, isError: boolean) =>
      setUploads((items) =>
        items.map((item) =>
          item.id === id ? { ...item, message, isError } : item,
        ),
      )
    try {
      const { duplicate } = await api.uploadPdf(file, controller.signal)
      // The list first, so the row does not blink between the two.
      await refresh()
      if (duplicate) finish('Already in the list', false)
      else removeUpload(id)
    } catch (error) {
      if (controller.signal.aborted) {
        // The server may have received the file before the abort.
        void refresh()
      } else {
        finish(toMessage(error), true)
      }
    } finally {
      controllers.current.delete(id)
    }
  }

  function removeUpload(id: string) {
    setUploads((items) => items.filter((item) => item.id !== id))
  }

  return {
    documents,
    loadError,
    uploads,
    /** Uploads files in parallel. */
    upload(files: File[]) {
      for (const file of files) void uploadOne(file)
    },
    /** Cancels an upload, or hides the message of a finished one. */
    dismissUpload(id: string) {
      controllers.current.get(id)?.abort()
      removeUpload(id)
    },
    /** Adds pasted text; throws if the server rejects it. */
    async addText(title: string, text: string) {
      await api.addText(title, text)
      await refresh()
    },
    /** Deletes a document; throws if the request fails. */
    async remove(id: number) {
      await api.deleteDocument(id)
      await refresh()
    },
  }
}
