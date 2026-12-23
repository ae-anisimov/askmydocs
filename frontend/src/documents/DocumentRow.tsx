import { useState } from 'react'

import { toMessage } from '../api/client'
import type { DocumentInfo } from '../api/types'
import styles from './Row.module.css'

interface Props {
  document: DocumentInfo
  onDelete: () => Promise<void>
}

/** One document with its status and the delete button. */
export function DocumentRow({ document, onDelete }: Props) {
  const [isConfirming, setIsConfirming] = useState(false)
  const [isDeleting, setIsDeleting] = useState(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  async function deleteNow() {
    setIsConfirming(false)
    setDeleteError(null)
    setIsDeleting(true)
    try {
      // On success the row disappears together with this state.
      await onDelete()
    } catch (error) {
      setDeleteError(toMessage(error))
      setIsDeleting(false)
    }
  }

  return (
    <li className={styles.row}>
      <div className={styles.main}>
        <p className={styles.title} title={document.title}>
          {document.title}
        </p>
        {isConfirming ? (
          <p className={styles.status}>
            Delete this document?{' '}
            <button
              type="button"
              className={styles.danger}
              onClick={() => void deleteNow()}
            >
              Delete
            </button>{' '}
            <button
              type="button"
              className={styles.link}
              autoFocus
              onClick={() => setIsConfirming(false)}
            >
              Cancel
            </button>
          </p>
        ) : (
          <Status document={document} isDeleting={isDeleting} />
        )}
        {deleteError !== null && (
          <p className={`${styles.status} ${styles.error}`} role="alert">
            {deleteError}
          </p>
        )}
      </div>
      {!isConfirming && !isDeleting && (
        <button
          type="button"
          className={styles.close}
          aria-label={`Delete ${document.title}`}
          // Only an indexed document is worth a question: nothing is
          // lost with the others.
          onClick={() =>
            document.status === 'ready'
              ? setIsConfirming(true)
              : void deleteNow()
          }
        >
          ×
        </button>
      )}
    </li>
  )
}

function Status({
  document,
  isDeleting,
}: {
  document: DocumentInfo
  isDeleting: boolean
}) {
  if (isDeleting) return <p className={styles.status}>Deleting…</p>
  switch (document.status) {
    case 'processing':
      return (
        <p className={styles.status}>
          <span className={styles.spinner} aria-hidden="true" />
          Processing
        </p>
      )
    case 'ready':
      return <p className={`${styles.status} ${styles.ready}`}>Ready</p>
    case 'error':
      return (
        <p className={`${styles.status} ${styles.error}`}>
          {document.error ?? 'Processing failed'}
        </p>
      )
  }
}
