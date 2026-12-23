import { useEffect, useState, type DragEvent } from 'react'

import styles from './UploadArea.module.css'

interface Props {
  onFiles: (files: File[]) => void
}

/** Drop zone for PDF files; a click opens the file picker. */
export function UploadArea({ onFiles }: Props) {
  const [isOver, setIsOver] = useState(false)

  // A file dropped past the zone would otherwise replace the app with
  // the PDF opened in this tab.
  useEffect(() => {
    const prevent = (event: Event) => event.preventDefault()
    window.addEventListener('dragover', prevent)
    window.addEventListener('drop', prevent)
    return () => {
      window.removeEventListener('dragover', prevent)
      window.removeEventListener('drop', prevent)
    }
  }, [])

  function handleDrop(event: DragEvent) {
    event.preventDefault()
    setIsOver(false)
    onFiles([...event.dataTransfer.files])
  }

  return (
    // A label opens the picker of the input inside it, no refs needed.
    <label
      className={`${styles.area} ${isOver ? styles.over : ''}`}
      onDragOver={() => setIsOver(true)}
      onDragLeave={() => setIsOver(false)}
      onDrop={handleDrop}
    >
      <input
        type="file"
        accept=".pdf,application/pdf"
        multiple
        className={styles.input}
        onChange={(event) => {
          onFiles([...(event.target.files ?? [])])
          // Otherwise choosing the same file again fires no event.
          event.target.value = ''
        }}
      />
      <span>Drop PDFs here</span>
      <span className={styles.hint}>or click to choose</span>
    </label>
  )
}
