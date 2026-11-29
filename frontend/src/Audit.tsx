import { useEffect, useState } from 'react'
import { getAudit, type AuditRow } from './api'

// Admin page: the latest 100 audit records (prompts, tool calls, tool results, answers)
export default function Audit({ token, onBack, onLogout }: { token: string; onBack: () => void; onLogout: () => void }) {
  const [rows, setRows] = useState<AuditRow[]>([])
  const [error, setError] = useState('')

  // Load (or reload) the rows from the API
  async function load() {
    try {
      setRows(await getAudit(token))
      setError('')
    } catch (err) {
      if ((err as Error).message === 'expired') return onLogout()
      setError((err as Error).message)
    }
  }

  // Load once when the page opens
  useEffect(() => { load() }, [])

  return (
    <div className="min-h-screen bg-slate-900 p-4 text-white">
      <header className="mb-4 flex items-center justify-between">
        <h1 className="font-semibold">📋 Audit Log (latest 100)</h1>
        <div className="space-x-4 text-sm">
          <button onClick={load} className="text-slate-400 hover:text-white">Refresh</button>
          <button onClick={onBack} className="text-slate-400 hover:text-white">Back to chat</button>
        </div>
      </header>
      {error && <p className="text-red-400">{error}</p>}
      <table className="w-full text-left text-sm">
        <thead className="text-slate-400">
          <tr><th className="p-2">Time</th><th className="p-2">User : Chat</th><th className="p-2">Event</th><th className="p-2">Tool</th><th className="p-2">Content</th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.LogID} className="border-t border-slate-800 align-top">
              <td className="whitespace-nowrap p-2">{r.LoggedAt}</td>
              <td className="break-all p-2">{r.SessionID}</td>
              <td className="p-2">{r.EventType}</td>
              <td className="p-2">{r.ToolName ?? '—'}</td>
              {/* Long content is cut to 200 characters; hover to see all of it */}
              <td className="p-2 text-slate-300" title={r.Content ?? ''}>{(r.Content ?? '').slice(0, 200)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
