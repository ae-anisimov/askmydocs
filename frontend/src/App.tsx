import styles from './App.module.css'

/** Screen layout: documents on the left, chat on the right. */
export function App() {
  return (
    <div className={styles.layout}>
      <aside className={styles.documents}>
        <h1 className={styles.title}>Ask My Docs</h1>
      </aside>
      <main className={styles.chat} />
    </div>
  )
}
