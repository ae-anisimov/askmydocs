import { useState } from 'react'

import { DocumentRow } from './DocumentRow'
import styles from './DocumentsPanel.module.css'
import { PasteTextDialog } from './PasteTextDialog'
import { UploadArea } from './UploadArea'
import { UploadRow } from './UploadRow'
import { useDocuments } from './useDocuments'

/** Left column: adding documents and their list. */
export function DocumentsPanel() {
  const {
    documents,
    loadError,
    uploads,
    upload,
    dismissUpload,
    addText,
    remove,
  } = useDocuments()
  const [isPasting, setIsPasting] = useState(false)

  const isEmpty = documents?.length === 0 && uploads.length === 0

  return (
    <>
      <UploadArea onFiles={upload} />
      <button
        type="button"
        className={styles.paste}
        onClick={() => setIsPasting(true)}
      >
        Paste text
      </button>
      {isPasting && (
        <PasteTextDialog
          onAdd={addText}
          onClose={() => setIsPasting(false)}
        />
      )}

      <h2 className={styles.heading}>Documents</h2>
      {loadError !== null && (
        <p className={styles.error} role="alert">
          {loadError}
        </p>
      )}
      {isEmpty && <p className={styles.empty}>No documents yet</p>}
      <ul className={styles.list}>
        {uploads.map((item) => (
          <UploadRow
            key={item.id}
            upload={item}
            onDismiss={() => dismissUpload(item.id)}
          />
        ))}
        {documents?.map((item) => (
          <DocumentRow
            key={item.id}
            document={item}
            onDelete={() => remove(item.id)}
          />
        ))}
      </ul>
    </>
  )
}
