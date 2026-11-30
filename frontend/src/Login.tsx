import { useState, type FormEvent } from 'react'
import { Loader2, Snowflake } from 'lucide-react'
import { login } from './api'

// Shared look for the text inputs (sky-blue outline when focused)
const inputClass =
  'mb-4 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20'

// Sign-in card: on success, hands the token up to App
export default function Login({ onLogin }: { onLogin: (token: string) => void }) {
  const [username, setUsername] = useState('dispatcher')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault() // stop the browser from reloading the page
    setLoading(true)
    setError('')
    try {
      onLogin(await login(username, password))
    } catch (err) {
      setError((err as Error).message)
      setLoading(false)
    }
  }

  return (
    <div className="grid min-h-screen place-items-center bg-slate-50 px-4 text-slate-900">
      <form onSubmit={submit} className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-8 shadow-xl">
        <div className="mb-6 flex items-center gap-3">
          <div className="grid size-10 place-items-center rounded-xl bg-sky-100 text-sky-600"><Snowflake /></div>
          <div>
            <h1 className="text-lg font-semibold">ColdChain AI</h1>
            <p className="text-sm text-slate-500">Sign in to the dispatch console</p>
          </div>
        </div>

        <label htmlFor="username" className="mb-1 block text-sm text-slate-600">Username</label>
        <input id="username" className={inputClass} value={username} autoComplete="username"
          onChange={(e) => setUsername(e.target.value)} />

        <label htmlFor="password" className="mb-1 block text-sm text-slate-600">Password</label>
        <input id="password" type="password" className={inputClass} value={password} autoComplete="current-password"
          onChange={(e) => setPassword(e.target.value)} />

        {error && <p className="mb-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-600">{error}</p>}

        <button disabled={loading} className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-600 py-2 font-medium text-white transition hover:bg-sky-500 disabled:opacity-60">
          {loading && <Loader2 size={16} className="animate-spin" />}
          {loading ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </div>
  )
}
