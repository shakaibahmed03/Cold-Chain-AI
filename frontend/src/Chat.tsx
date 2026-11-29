import { useState, type FormEvent } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { streamChat } from './api'

// One chat bubble; assistant bubbles also list the tools used to answer
type Message = { role: 'user' | 'assistant'; text: string; steps: string[] }

export default function Chat({ token, onLogout, onOpenAudit }: { token: string; onLogout: () => void; onOpenAudit?: () => void }) {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [threadId, setThreadId] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  // Change only the last bubble (the answer that is still streaming in)
  function updateLast(change: (m: Message) => Message) {
    setMessages((all) => [...all.slice(0, -1), change(all[all.length - 1])])
  }

  async function send(e: FormEvent) {
    e.preventDefault()
    if (!input.trim() || busy) return
    const question = input
    setInput('')
    setBusy(true)
    // Show the question plus an empty answer bubble that fills in as events arrive
    setMessages((all) => [
      ...all,
      { role: 'user', text: question, steps: [] },
      { role: 'assistant', text: '', steps: [] },
    ])
    try {
      await streamChat(question, threadId, token, (event, data) => {
        if (event === 'tool_call') updateLast((m) => ({ ...m, steps: [...m.steps, `🔧 ${data.tool}`] }))
        if (event === 'answer') updateLast((m) => ({ ...m, text: data.text }))
        if (event === 'error') updateLast((m) => ({ ...m, text: `⚠️ ${data.message}` }))
        if (event === 'done') setThreadId(data.thread_id) // reuse it so the agent remembers this chat
      })
    } catch (err) {
      if ((err as Error).message === 'expired') return onLogout()
      updateLast((m) => ({ ...m, text: `⚠️ ${(err as Error).message}` }))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex h-screen flex-col bg-slate-900 text-white">
      <header className="flex items-center justify-between border-b border-slate-700 p-4">
        <h1 className="font-semibold">🧊 Cold-Chain Dispatch</h1>
        <div className="space-x-4 text-sm">
          {/* Only admins get this button; the server also blocks non-admins with 403 */}
          {onOpenAudit && <button onClick={onOpenAudit} className="text-slate-400 hover:text-white">Audit log</button>}
          <button onClick={onLogout} className="text-slate-400 hover:text-white">Log out</button>
        </div>
      </header>

      <main className="flex-1 space-y-4 overflow-y-auto p-4">
        {messages.map((m, i) => (
          <div key={i} className={m.role === 'user'
            ? 'ml-auto max-w-xl rounded-xl bg-sky-700 p-3'
            : 'max-w-3xl rounded-xl bg-slate-800 p-3'}>
            {m.steps.map((s, j) => <p key={j} className="text-xs text-slate-400">{s}</p>)}
            {m.text
              ? <div className="prose prose-invert max-w-none"><Markdown remarkPlugins={[remarkGfm]}>{m.text}</Markdown></div>
              : <p className="text-slate-400">Thinking…</p>}
          </div>
        ))}
      </main>

      <form onSubmit={send} className="flex gap-2 border-t border-slate-700 p-4">
        <input className="flex-1 rounded bg-slate-800 p-2" value={input}
          onChange={(e) => setInput(e.target.value)} placeholder="Ask about shipments, weather or SOP rules..." />
        <button disabled={busy} className="rounded bg-sky-600 px-4 font-medium hover:bg-sky-500 disabled:opacity-50">Send</button>
      </form>
    </div>
  )
}
