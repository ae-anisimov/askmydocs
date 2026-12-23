import styles from './Row.module.css'
import type { Upload } from './useDocuments'

interface Props {
  upload: Upload
  onDismiss: () => void
}

/** A file on its way to the server, or the reason it was not added. */
export function UploadRow({ upload, onDismiss }: Props) {
  const isSending = upload.message === null
  return (
    <li className={styles.row}>
      <div className={styles.main}>
        <p className={styles.title} title={upload.name}>
          {upload.name}
        </p>
        {isSending ? (
          <p className={styles.status}>
            <span className={styles.spinner} aria-hidden="true" />
            Uploading
          </p>
        ) : (
          <p
            className={`${styles.status} ${upload.isError ? styles.error : ''}`}
            role="status"
          >
            {upload.message}
          </p>
        )}
      </div>
      <button
        type="button"
        className={styles.close}
        aria-label={`${isSending ? 'Cancel' : 'Dismiss'} ${upload.name}`}
        onClick={onDismiss}
      >
        ×
      </button>
    </li>
  )
}
