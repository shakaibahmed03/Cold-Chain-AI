import { useEffect, useRef, useState, type FormEvent } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { ArrowUp, Check, Loader2, Snowflake } from 'lucide-react'
import { streamChat } from './api'

// Friendly names for the agent's tools, shown while they run
const TOOL_LABELS: Record<string, string> = {
  query_telemetry_db: 'Querying fleet database',
  fetch_corridor_conditions: 'Checking live weather',
  search_compliance_sop: 'Searching SOP rules',
}

// Example questions on the empty screen: one click to try the agent
const SUGGESTIONS = [
  'Find shipments near Los Angeles (33.8, -118.1), check the weather there, and tell me if any violate the perishables SOP.',
  'What temperature range must fresh perishables stay in?',
  'How many High Risk readings have a delay probability above 0.65?',
  'What should we do when port congestion is above 7?',
]

type Step = { tool: string; done: boolean }
type Message = { role: 'user' | 'assistant'; text: string; steps: Step[] }

export default function Chat({ token, onLogout }: { token: string; onLogout: () => void }) {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [threadId, setThreadId] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  // Keep the newest message in view
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  // Change only the last bubble (the answer that is still streaming in)
  function updateLast(change: (m: Message) => Message) {
    setMessages((all) => [...all.slice(0, -1), change(all[all.length - 1])])
  }

  async function ask(question: string) {
    if (!question.trim() || busy) return
    setInput('')
    setBusy(true)
    setMessages((all) => [
      ...all,
      { role: 'user', text: question, steps: [] },
      { role: 'assistant', text: '', steps: [] },
    ])
    try {
      await streamChat(question, threadId, token, (event, data) => {
        // A tool started: show it as running
        if (event === 'tool_call') updateLast((m) => ({ ...m, steps: [...m.steps, { tool: data.tool, done: false }] }))
        // A tool finished: tick its first still-running step
        if (event === 'tool_result')
          updateLast((m) => {
            const i = m.steps.findIndex((s) => s.tool === data.tool && !s.done)
            return { ...m, steps: m.steps.map((s, j) => (j === i ? { ...s, done: true } : s)) }
          })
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

  function submit(e: FormEvent) {
    e.preventDefault()
    ask(input)
  }

  return (
    <>
      <header className="border-b border-slate-200 px-6 py-4">
        <h1 className="font-semibold">Dispatch Console</h1>
        <p className="text-xs text-slate-500">Ask about shipments, live weather and SOP rules</p>
      </header>

      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-3xl space-y-6 px-6 py-8">
          {messages.length === 0 && (
            // Empty state: welcome + example questions
            <div className="pt-12 text-center">
              <div className="mx-auto mb-4 grid size-12 place-items-center rounded-xl bg-sky-100 text-sky-600"><Snowflake /></div>
              <h2 className="mb-8 text-2xl font-semibold">How can I help with your fleet today?</h2>
              <div className="grid gap-3 text-left sm:grid-cols-2">
                {SUGGESTIONS.map((q) => (
                  <button key={q} onClick={() => ask(q)}
                    className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-slate-600 transition hover:border-slate-400 hover:text-slate-900">
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m, i) =>
            m.role === 'user' ? (
              <div key={i} className="ml-auto w-fit max-w-[80%] rounded-2xl rounded-br-sm bg-sky-600 px-4 py-2.5 text-white">{m.text}</div>
            ) : (
              <div key={i} className="flex gap-3">
                <div className="grid size-8 shrink-0 place-items-center rounded-lg bg-sky-100 text-sky-600"><Snowflake size={16} /></div>
                <div className="min-w-0 flex-1 space-y-3">
                  {m.steps.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {m.steps.map((s, j) => (
                        <span key={j} className="flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-500">
                          {s.done ? <Check size={12} className="text-emerald-600" /> : <Loader2 size={12} className="animate-spin" />}
                          {TOOL_LABELS[s.tool] ?? s.tool}
                        </span>
                      ))}
                    </div>
                  )}
                  {m.text ? (
                    <div className="prose prose-sm max-w-none"><Markdown remarkPlugins={[remarkGfm]}>{m.text}</Markdown></div>
                  ) : (
                    <p className="flex items-center gap-2 text-sm text-slate-500"><Loader2 size={14} className="animate-spin" /> Thinking…</p>
                  )}
                </div>
              </div>
            ),
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      <form onSubmit={submit} className="mx-auto w-full max-w-3xl px-6 pb-6">
        <div className="flex items-center gap-2 rounded-2xl border border-slate-300 bg-white p-2 focus-within:border-sky-500">
          <input className="flex-1 bg-transparent px-2 py-1.5 outline-none placeholder:text-slate-400" value={input}
            onChange={(e) => setInput(e.target.value)} placeholder="Ask about shipments, weather or SOP rules…" />
          <button disabled={busy || !input.trim()} aria-label="Send"
            className="grid size-9 place-items-center rounded-xl bg-sky-600 text-white transition hover:bg-sky-500 disabled:opacity-40">
            <ArrowUp size={18} />
          </button>
        </div>
        <p className="mt-2 text-center text-xs text-slate-500">Answers use historical fleet data, live weather and company SOPs.</p>
      </form>
    </>
  )
}
