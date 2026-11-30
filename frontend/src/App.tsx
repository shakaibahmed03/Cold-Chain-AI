import { useState } from 'react'
import Audit from './Audit'
import Chat from './Chat'
import Layout from './Layout'
import Login from './Login'
import { tokenInfo } from './api'

// Login until we have a token; then the sidebar layout with the chat or audit page
export default function App() {
  // The token is kept in localStorage so a page refresh doesn't log you out
  const [token, setToken] = useState(localStorage.getItem('token'))
  const [page, setPage] = useState<'chat' | 'audit'>('chat')
  // Changing this number gives Chat a fresh start (empty messages, new thread)
  const [chatKey, setChatKey] = useState(0)

  function saveToken(t: string | null) {
    if (t) localStorage.setItem('token', t)
    else localStorage.removeItem('token')
    setToken(t)
    setPage('chat')
  }

  if (!token) return <Login onLogin={saveToken} />
  const { user, role } = tokenInfo(token)
  const logout = () => saveToken(null)

  return (
    <Layout user={user} role={role} page={page} onNavigate={setPage} onLogout={logout}
      onNewChat={() => { setChatKey((k) => k + 1); setPage('chat') }}>
      {/* Chat stays loaded (just hidden) so its messages survive a visit to the audit page */}
      <div className={page === 'chat' ? 'flex min-h-0 flex-1 flex-col' : 'hidden'}>
        <Chat key={chatKey} token={token} onLogout={logout} />
      </div>
      {page === 'audit' && <Audit token={token} onLogout={logout} />}
    </Layout>
  )
}
