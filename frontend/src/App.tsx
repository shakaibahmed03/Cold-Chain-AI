import { useState } from 'react'
import Audit from './Audit'
import Chat from './Chat'
import Login from './Login'
import { roleFromToken } from './api'

// Shows the login page until we have a token, then the chat
export default function App() {
  // The token is kept in localStorage so a page refresh doesn't log you out
  const [token, setToken] = useState(localStorage.getItem('token'))
  const [page, setPage] = useState<'chat' | 'audit'>('chat')

  function saveToken(t: string | null) {
    if (t) localStorage.setItem('token', t)
    else localStorage.removeItem('token')
    setToken(t)
    setPage('chat')
  }

  if (!token) return <Login onLogin={saveToken} />
  const isAdmin = roleFromToken(token) === 'admin'

  return (
    <>
      {/* Chat stays loaded (just hidden) so its messages survive a visit to the audit page */}
      <div className={page === 'chat' ? '' : 'hidden'}>
        <Chat token={token} onLogout={() => saveToken(null)} onOpenAudit={isAdmin ? () => setPage('audit') : undefined} />
      </div>
      {page === 'audit' && <Audit token={token} onBack={() => setPage('chat')} onLogout={() => saveToken(null)} />}
    </>
  )
}
