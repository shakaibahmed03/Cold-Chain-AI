import { useState, type FormEvent } from 'react'
import { login } from './api'

// Login form: on success, hands the token up to App
export default function Login({ onLogin }: { onLogin: (token: string) => void }) {
  const [username, setUsername] = useState('dispatcher')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')

  async function submit(e: FormEvent) {
    e.preventDefault() // stop the browser from reloading the page
    try {
      onLogin(await login(username, password))
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <div className="grid min-h-screen place-items-center bg-slate-900">
      <form onSubmit={submit} className="w-80 space-y-3 rounded-xl bg-slate-800 p-6 text-white">
        <h1 className="text-xl font-semibold">🧊 Cold-Chain Dispatch</h1>
        <input className="w-full rounded bg-slate-700 p-2" value={username}
          onChange={(e) => setUsername(e.target.value)} placeholder="Username" />
        <input className="w-full rounded bg-slate-700 p-2" type="password" value={password}
          onChange={(e) => setPassword(e.target.value)} placeholder="Password" />
        {error && <p className="text-sm text-red-400">{error}</p>}
        <button className="w-full rounded bg-sky-600 p-2 font-medium hover:bg-sky-500">Log in</button>
      </form>
    </div>
  )
}
