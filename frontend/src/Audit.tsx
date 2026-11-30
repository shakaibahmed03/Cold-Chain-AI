import { useEffect, useState } from 'react'
import { RefreshCw } from 'lucide-react'
import { getAudit, type AuditRow } from './api'

// Badge colour for each event type
const EVENT_STYLES: Record<string, string> = {
  USER_PROMPT: 'bg-sky-100 text-sky-600',
  TOOL_CALL: 'bg-amber-100 text-amber-700',
  TOOL_RESULT: 'bg-violet-100 text-violet-700',
  FINAL_ANSWER: 'bg-emerald-100 text-emerald-700',
}

// Admin page: the latest 100 audit records
export default function Audit({ token, onLogout }: { token: string; onLogout: () => void }) {
  const [rows, setRows] = useState<AuditRow[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  // Load (or reload) the rows from the API
  async function load() {
    setLoading(true)
    try {
      setRows(await getAudit(token))
      setError('')
    } catch (err) {
      if ((err as Error).message === 'expired') return onLogout()
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  // Load once when the page opens
  useEffect(() => { load() }, [])

  return (
    <>
      <header className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
        <div>
          <h1 className="font-semibold">Audit Log</h1>
          <p className="text-xs text-slate-500">Latest 100 events: prompts, tool calls, results and answers</p>
        </div>
        <button onClick={load} className="flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-1.5 text-sm transition hover:bg-slate-100">
          <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </header>

      <div className="flex-1 overflow-auto p-6">
        {error && <p className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p>}
        <table className="w-full rounded-xl border border-slate-200 text-left text-sm">
          <thead className="sticky top-0 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              {['Time', 'User', 'Event', 'Tool', 'Content'].map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {rows.map((r) => (
              <tr key={r.LogID} className="align-top transition hover:bg-slate-50">
                {/* Stored in UTC; shown in the viewer's local time */}
                <td className="whitespace-nowrap px-4 py-3 text-slate-500">{new Date(r.LoggedAt + 'Z').toLocaleString()}</td>
                <td className="max-w-40 truncate px-4 py-3">{r.SessionID.split(':')[0]}</td>
                <td className="px-4 py-3">
                  <span className={`rounded px-2 py-0.5 text-xs font-medium ${EVENT_STYLES[r.EventType] ?? 'bg-slate-100 text-slate-600'}`}>{r.EventType}</span>
                </td>
                <td className="px-4 py-3 font-mono text-xs text-slate-500">{r.ToolName ?? '—'}</td>
                {/* Two lines max; hover to see everything */}
                <td className="max-w-md px-4 py-3 text-slate-600" title={r.Content ?? ''}><p className="line-clamp-2">{r.Content}</p></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}
