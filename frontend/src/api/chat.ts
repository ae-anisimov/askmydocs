import { ApiError, request } from './client'
import { readSse } from './sse'
import type { ChatEvent } from './types'

/**
 * Asks a question and yields the answer as it is written.
 *
 * The last event is always `done` or `error`.
 *
 * @throws ApiError if the request fails or the connection breaks.
 */
export async function* askQuestion(
  question: string,
  signal: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const response = await request('/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
    signal,
  })
  try {
    for await (const { event, data } of readSse(response.body!)) {
      const message = { type: event, ...JSON.parse(data) } as ChatEvent
      yield message
      if (message.type === 'done' || message.type === 'error') return
    }
  } catch (error) {
    if (signal.aborted) throw error
    throw new ApiError('Connection lost', null)
  }
  // The stream ended without a final event: the server went down.
  throw new ApiError('Connection lost', null)
}
