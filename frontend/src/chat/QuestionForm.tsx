import { useState, type FormEvent, type KeyboardEvent } from 'react'

import styles from './QuestionForm.module.css'

// The limit of the backend, see ChatRequest in schemas.py.
const MAX_LENGTH = 2000

interface Props {
  isAnswering: boolean
  onAsk: (question: string) => void
  onStop: () => void
}

/** Question field: Enter sends, Shift+Enter starts a new line. */
export function QuestionForm({ isAnswering, onAsk, onStop }: Props) {
  const [question, setQuestion] = useState('')

  function send() {
    const trimmed = question.trim()
    // The next question can be typed during an answer, but not sent.
    if (trimmed === '' || isAnswering) return
    onAsk(trimmed)
    setQuestion('')
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    send()
  }

  function handleKeyDown(event: KeyboardEvent) {
    // While an input method is composing (Japanese, Chinese), Enter
    // confirms the word.
    if (event.key !== 'Enter' || event.shiftKey) return
    if (event.nativeEvent.isComposing) return
    event.preventDefault()
    send()
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit}>
      <textarea
        className={styles.input}
        rows={1}
        value={question}
        maxLength={MAX_LENGTH}
        placeholder="Ask about your documents"
        aria-label="Question"
        onChange={(event) => setQuestion(event.target.value)}
        onKeyDown={handleKeyDown}
      />
      {isAnswering ? (
        <button type="button" className={styles.button} onClick={onStop}>
          Stop
        </button>
      ) : (
        <button
          type="submit"
          className={styles.button}
          disabled={question.trim() === ''}
        >
          Ask
        </button>
      )}
    </form>
  )
}
