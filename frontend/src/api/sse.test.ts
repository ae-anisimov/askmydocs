import { expect, test } from 'vitest'

import { readSse, type SseMessage } from './sse'

/** Reads the text cut into chunks of the given number of bytes. */
async function read(text: string, chunkBytes: number) {
  const bytes = new TextEncoder().encode(text)
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (let i = 0; i < bytes.length; i += chunkBytes) {
        controller.enqueue(bytes.slice(i, i + chunkBytes))
      }
      controller.close()
    },
  })
  const messages: SseMessage[] = []
  for await (const message of readSse(body)) messages.push(message)
  return messages
}

// One byte per chunk also splits every Cyrillic letter in two.
test.each([1, 7, 1000])('reads events from chunks of %i bytes', async (n) => {
  const text =
    'event: delta\ndata: {"text":"Привет"}\n\nevent: done\ndata: {}\n\n'
  expect(await read(text, n)).toEqual([
    { event: 'delta', data: '{"text":"Привет"}' },
    { event: 'done', data: '{}' },
  ])
})

test('supports CRLF, comments and several data lines', async () => {
  const text = ': ping\r\n\r\nevent: x\r\ndata: a\r\ndata: b\r\n\r\n'
  expect(await read(text, 1000)).toEqual([{ event: 'x', data: 'a\nb' }])
})

test('drops an event cut off by the end of the stream', async () => {
  expect(await read('data: 1\n\ndata: 2', 1000)).toEqual([
    { event: 'message', data: '1' },
  ])
})
