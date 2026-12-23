import { useEffect, useRef } from 'react'

import { Answer } from './Answer'
import styles from './ChatPanel.module.css'
import { QuestionForm } from './QuestionForm'
import { useChat } from './useChat'

// Closer to the end than this counts as reading the latest text.
const NEAR_END_PX = 60

/** Right column: the conversation and the question field. */
export function ChatPanel() {
  const { exchanges, isAnswering, ask, stop } = useChat()
  const messages = useRef<HTMLDivElement>(null)
  const followsEnd = useRef(true)
  const lastTop = useRef(0)

  function trackScroll(element: HTMLElement) {
    const { scrollHeight, scrollTop, clientHeight } = element
    const toEnd = scrollHeight - scrollTop - clientHeight
    // When the content gets shorter, the browser moves the position up
    // too, but then it is exactly at the end.
    if (scrollTop < lastTop.current && toEnd > 1) {
      followsEnd.current = false
    } else if (scrollTop > lastTop.current && toEnd < NEAR_END_PX) {
      followsEnd.current = true
    }
    lastTop.current = scrollTop
  }

  // Follow the growing answer, unless the user has scrolled up to read.
  useEffect(() => {
    const element = messages.current
    if (!element) return
    // The scroll event comes later than the scrolling itself; without
    // this check the next piece of text would pull the user back.
    trackScroll(element)
    if (!followsEnd.current) return
    element.scrollTop = element.scrollHeight
    lastTop.current = element.scrollTop
  }, [exchanges])

  return (
    <div className={styles.panel}>
      <div
        ref={messages}
        className={styles.messages}
        onScroll={(event) => trackScroll(event.currentTarget)}
      >
        <div className={styles.column}>
          {exchanges.length === 0 && (
            <p className={styles.empty}>
              Ask a question, and the answer will come from your documents
              with links to the sources.
            </p>
          )}
          {exchanges.map((exchange) => (
            <article key={exchange.id} className={styles.exchange}>
              <p className={styles.question}>{exchange.question}</p>
              <Answer exchange={exchange} />
            </article>
          ))}
        </div>
      </div>
      <div className={styles.column}>
        <QuestionForm
          isAnswering={isAnswering}
          onAsk={(question) => {
            followsEnd.current = true
            void ask(question)
          }}
          onStop={stop}
        />
      </div>
    </div>
  )
}
