import { memo, useMemo } from 'react'
import Markdown, { type Components } from 'react-markdown'

import { documentFileUrl } from '../api/documents'
import styles from './Answer.module.css'
import { findCited, rehypeCitations } from './citations'
import { SourceList } from './SourceList'
import type { Exchange } from './useChat'

// An image would be requested at once, so a document with hidden
// instructions could make the answer send data to someone's server.
const DISALLOWED = ['img']

interface Props {
  exchange: Exchange
}

/**
 * An answer with the sources it cites.
 *
 * `memo`: while one answer is streamed, the earlier ones are not parsed
 * again on every piece.
 */
export const Answer = memo(function Answer({ exchange }: Props) {
  const { answer, sources, status, error } = exchange

  const known = useMemo(
    () => new Set(sources.map((source) => source.number)),
    [sources],
  )
  const cited = findCited(answer, known)

  // The same functions on every render: new ones would be new component
  // types for React, and it would recreate the links, losing focus.
  const components = useMemo<Components>(
    () => ({
      cite({ children }) {
        const number = Number(children)
        const source = sources.find((item) => item.number === number)
        if (!source) return <>{children}</>
        const { document_id, title, page } = source
        const place = page === null ? title : `${title}, page ${page}`
        return (
          <a
            className={styles.citation}
            href={documentFileUrl(document_id, page)}
            target="_blank"
            rel="noreferrer"
            title={place}
            aria-label={`Source ${number}: ${place}`}
          >
            {number}
          </a>
        )
      },
      a({ href, children }) {
        return (
          <a href={href} target="_blank" rel="noreferrer">
            {children}
          </a>
        )
      },
    }),
    [sources],
  )

  return (
    <div className={styles.answer}>
      {status === 'streaming' && answer === '' && (
        <p className={styles.note} role="status">
          {sources.length === 0 ? 'Searching…' : 'Writing the answer…'}
        </p>
      )}
      <div className={styles.text}>
        <Markdown
          disallowedElements={DISALLOWED}
          rehypePlugins={[[rehypeCitations, known]]}
          components={components}
        >
          {answer}
        </Markdown>
      </div>
      {status === 'stopped' && <p className={styles.note}>Stopped</p>}
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {cited.size > 0 && (
        <SourceList
          sources={sources.filter((source) => cited.has(source.number))}
        />
      )}
    </div>
  )
})
