import type { Root } from 'hast'
import { expect, test } from 'vitest'

import { findCited, rehypeCitations } from './citations'

const known = new Set([1, 2, 3])

test.each([
  ['One [1], two [3][1].', [1, 3]],
  ['Both [1, 2].', [1, 2]],
  ['Not a source [9], not a number [a].', []],
  ['Not finished yet [2', []],
  ['Inline `m[1]` and\n```\nm[2]\n```\ntext [3]', [3]],
  ['Fence still open [1]\n```\nm[2]', [1]],
])('finds citations in %j', (answer, expected) => {
  expect([...findCited(answer, known)]).toEqual(expected)
})

test('replaces citations in text but not in code', () => {
  const text = (value: string) => ({ type: 'text' as const, value })
  const element = (tagName: string, value: string) => ({
    type: 'element' as const,
    tagName,
    properties: {},
    children: [text(value)],
  })
  const tree: Root = {
    type: 'root',
    children: [element('p', 'See [2] and [9].'), element('code', 'm[1]')],
  }

  rehypeCitations(known)(tree)

  expect(tree.children).toEqual([
    {
      ...element('p', ''),
      children: [text('See '), element('cite', '2'), text(' and [9].')],
    },
    element('code', 'm[1]'),
  ])
})
