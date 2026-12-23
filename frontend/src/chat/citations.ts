import type { Element, ElementContent, Root } from 'hast'

// "[1]" as the prompt asks, and "[1, 3]" as models sometimes write.
const CITATION = /\[(\d+(?:\s*,\s*\d+)*)\]/g

// Fenced and inline code; an unclosed fence is still being streamed.
const CODE = /```[\s\S]*?(?:```|$)|`[^`\n]*`/g

// `items[1]` in code is not a citation; nor is anything inside a link,
// where another link is not allowed.
const SKIPPED_TAGS = new Set(['code', 'pre', 'a'])

/** Returns the numbers of known sources cited in a Markdown answer. */
export function findCited(answer: string, known: Set<number>): Set<number> {
  const cited = new Set<number>()
  for (const match of answer.replace(CODE, '').matchAll(CITATION)) {
    for (const number of parseNumbers(match, known) ?? []) cited.add(number)
  }
  return cited
}

/**
 * Rehype plugin: replaces citations in the text with `<cite>` elements.
 *
 * It works on the parsed tree, after Markdown is converted, so it never
 * breaks the markup. Numbers without a source stay plain text.
 */
export function rehypeCitations(known: Set<number>) {
  return (tree: Root) => replaceIn(tree, known)
}

function replaceIn(parent: Root | Element, known: Set<number>) {
  const children = parent.children as ElementContent[]
  parent.children = children.flatMap((child) => {
    if (child.type === 'text') return splitText(child.value, known)
    if (child.type === 'element' && !SKIPPED_TAGS.has(child.tagName)) {
      replaceIn(child, known)
    }
    return [child]
  })
}

function splitText(text: string, known: Set<number>): ElementContent[] {
  const nodes: ElementContent[] = []
  let end = 0
  for (const match of text.matchAll(CITATION)) {
    const numbers = parseNumbers(match, known)
    if (!numbers) continue
    nodes.push({ type: 'text', value: text.slice(end, match.index) })
    for (const number of numbers) {
      nodes.push({
        type: 'element',
        tagName: 'cite',
        properties: {},
        children: [{ type: 'text', value: String(number) }],
      })
    }
    end = match.index + match[0].length
  }
  nodes.push({ type: 'text', value: text.slice(end) })
  return nodes
}

/** Returns `null` if any number has no source: it is not a citation. */
function parseNumbers(
  match: RegExpMatchArray,
  known: Set<number>,
): number[] | null {
  const numbers = match[1]!.split(',').map(Number)
  return numbers.every((number) => known.has(number)) ? numbers : null
}
