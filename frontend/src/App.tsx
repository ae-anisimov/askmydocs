import styles from './App.module.css'
import { ChatPanel } from './chat/ChatPanel'
import { DocumentsPanel } from './documents/DocumentsPanel'
import { ThemeButton } from './ThemeButton'

/** Screen layout: documents on the left, chat on the right. */
export function App() {
  return (
    <div className={styles.layout}>
      <aside className={styles.documents}>
        <header className={styles.header}>
          <h1 className={styles.title}>Ask My Docs</h1>
          <ThemeButton />
        </header>
        <DocumentsPanel />
      </aside>
      <main className={styles.chat}>
        <ChatPanel />
      </main>
    </div>
  )
}
