// Ask the API for a login token
export async function login(username: string, password: string): Promise<string> {
  const res = await fetch('/api/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  if (!res.ok) throw new Error('Wrong username or password')
  return (await res.json()).access_token
}

// Send a question; onEvent runs for each streamed step (tool_call, tool_result, answer, error, done)
export async function streamChat(
  message: string,
  threadId: string | null,
  token: string,
  onEvent: (event: string, data: any) => void,
) {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ message, thread_id: threadId }),
  })
  if (res.status === 401) throw new Error('expired')
  if (res.status === 429) throw new Error('Too many requests, wait a minute')
  if (!res.ok) throw new Error(`Server error ${res.status}`)

  // Read the stream piece by piece; each event ends with a blank line
  const reader = res.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split('\n\n')
    buffer = parts.pop()! // the last piece may be cut off; keep it for the next read
    for (const part of parts) {
      const event = part.match(/^event: (.*)$/m)?.[1]
      const data = part.match(/^data: (.*)$/m)?.[1]
      if (event && data) onEvent(event, JSON.parse(data))
    }
  }
}
