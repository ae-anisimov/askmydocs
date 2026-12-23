/** A failed request; the message can be shown to the user. */
export class ApiError extends Error {
  readonly status: number | null

  constructor(message: string, status: number | null) {
    super(message)
    this.status = status
  }
}

/**
 * Sends a request to the backend.
 *
 * `fetch` itself rejects only when there is no response, so HTTP error
 * statuses are turned into exceptions here.
 *
 * @throws ApiError on a failed request; an aborted one throws the
 *   original `AbortError`.
 */
export async function request(
  path: string,
  init?: RequestInit,
): Promise<Response> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, init)
  } catch (error) {
    if (init?.signal?.aborted) throw error
    throw new ApiError('Cannot reach the server', null)
  }
  if (!response.ok) {
    throw new ApiError(await errorMessage(response), response.status)
  }
  return response
}

/** Returns the text to show for any caught value. */
export function toMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong'
}

async function errorMessage(response: Response): Promise<string> {
  // `detail` is a string for our own errors and a list for validation
  // errors; a proxy error has no JSON at all.
  const body = await response.json().catch(() => null)
  const detail: unknown = body?.detail
  if (typeof detail === 'string') return detail
  return `Server error (${response.status})`
}
