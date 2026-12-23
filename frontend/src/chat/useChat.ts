import { useEffect, useRef, useState } from 'react'

import { askQuestion } from '../api/chat'
import { toMessage } from '../api/client'
import type { Source } from '../api/types'

/** A question with its answer, complete or still being written. */
export interface Exchange {
  id: string
  question: string
  /** Markdown received so far. */
  answer: string
  /** Everything the LLM was given, not only what it cited. */
  sources: Source[]
  status: 'streaming' | 'done' | 'stopped' | 'error'
  error: string | null
}

/** The conversation on the screen; it is not stored anywhere. */
export function useChat() {
  const [exchanges, setExchanges] = useState<Exchange[]>([])
  const controller = useRef<AbortController | null>(null)

  // Leaving the screen must not keep the LLM working.
  useEffect(() => () => controller.current?.abort(), [])

  async function ask(question: string) {
    const id = crypto.randomUUID()
    const current = new AbortController()
    controller.current = current
    // Takes a function of the old state: events come faster than React
    // renders, so `exchanges` from this closure would be outdated.
    const update = (change: (old: Exchange) => Partial<Exchange>) =>
      setExchanges((items) =>
        items.map((item) =>
          item.id === id ? { ...item, ...change(item) } : item,
        ),
      )
    setExchanges((items) => [
      ...items,
      {
        id,
        question,
        answer: '',
        sources: [],
        status: 'streaming',
        error: null,
      },
    ])
    try {
      for await (const event of askQuestion(question, current.signal)) {
        switch (event.type) {
          case 'sources':
            update(() => ({ sources: event.sources }))
            break
          case 'delta':
            update((old) => ({ answer: old.answer + event.text }))
            break
          case 'done':
            update(() => ({ status: 'done' }))
            break
          case 'error':
            update(() => ({ status: 'error', error: event.message }))
            break
        }
      }
    } catch (error) {
      update(() =>
        current.signal.aborted
          ? { status: 'stopped' }
          : { status: 'error', error: toMessage(error) },
      )
    }
  }

  return {
    exchanges,
    isAnswering: exchanges.at(-1)?.status === 'streaming',
    ask,
    /** Stops the current answer; the text received so far stays. */
    stop: () => controller.current?.abort(),
  }
}
