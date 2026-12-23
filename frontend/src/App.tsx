import styles from './App.module.css'
import { ChatPanel } from './chat/ChatPanel'
import { DocumentsPanel } from './documents/DocumentsPanel'

/** Screen layout: documents on the left, chat on the right. */
export function App() {
  return (
    <div className={styles.layout}>
      <aside className={styles.documents}>
        <h1 className={styles.title}>Ask My Docs</h1>
        <DocumentsPanel />
      </aside>
      <main className={styles.chat}>
        <ChatPanel />
      </main>
    </div>
  )
}
