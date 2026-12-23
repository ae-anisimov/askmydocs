import { useEffect, useRef, useState, type FormEvent } from 'react'

import { toMessage } from '../api/client'
import styles from './PasteTextDialog.module.css'

interface Props {
  onAdd: (title: string, text: string) => Promise<void>
  onClose: () => void
}

/** Modal form that turns pasted text into a document. */
export function PasteTextDialog({ onAdd, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [title, setTitle] = useState('')
  const [text, setText] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Only showModal() blocks the page behind and traps the focus; the
  // `open` attribute does not.
  useEffect(() => {
    dialog.current?.showModal()
  }, [])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setIsSaving(true)
    setError(null)
    try {
      await onAdd(title, text)
      onClose()
    } catch (caught) {
      setError(toMessage(caught))
      setIsSaving(false)
    }
  }

  const canSave = title.trim() !== '' && text.trim() !== '' && !isSaving

  return (
    <dialog
      ref={dialog}
      className={styles.dialog}
      aria-labelledby="paste-text-heading"
      onClose={onClose}
    >
      <form className={styles.form} onSubmit={handleSubmit}>
        <h2 id="paste-text-heading" className={styles.heading}>
          Paste text
        </h2>
        <label className={styles.field}>
          Title
          <input
            value={title}
            maxLength={200}
            onChange={(event) => setTitle(event.target.value)}
          />
        </label>
        <label className={styles.field}>
          Text
          <textarea
            rows={12}
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
        </label>
        {error !== null && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
        <div className={styles.actions}>
          <button type="button" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className={styles.primary} disabled={!canSave}>
            {isSaving ? 'Adding…' : 'Add'}
          </button>
        </div>
      </form>
    </dialog>
  )
}
