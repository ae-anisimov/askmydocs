import { documentFileUrl } from '../api/documents'
import type { Source } from '../api/types'
import styles from './SourceList.module.css'

interface Props {
  /** Only the cited ones. */
  sources: Source[]
}

/** Links to the cited pages; each opens the document in a new tab. */
export function SourceList({ sources }: Props) {
  return (
    <section aria-label="Sources">
      <h2 className={styles.heading}>Sources</h2>
      <ul className={styles.list}>
        {groupByPage(sources).map(({ url, numbers, title, page }) => (
          <li key={url}>
            <a
              className={styles.link}
              href={url}
              target="_blank"
              rel="noreferrer"
            >
              {numbers.map((number) => (
                <span key={number} className={styles.number}>
                  {number}
                </span>
              ))}
              <span className={styles.title}>{title}</span>
              {/* Pasted text has no pages. */}
              {page !== null && (
                <span className={styles.page}>page {page}</span>
              )}
            </a>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Fragments of one page would be identical links, so they are merged. */
function groupByPage(sources: Source[]) {
  const groups = new Map<
    string,
    { url: string; numbers: number[]; title: string; page: number | null }
  >()
  for (const { number, document_id, title, page } of sources) {
    const url = documentFileUrl(document_id, page)
    const group = groups.get(url)
    if (group) group.numbers.push(number)
    else groups.set(url, { url, numbers: [number], title, page })
  }
  return [...groups.values()]
}
