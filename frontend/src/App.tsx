import { useState } from 'react'
import Chat from './Chat'
import Login from './Login'

// Shows the login page until we have a token, then the chat
export default function App() {
  // The token is kept in localStorage so a page refresh doesn't log you out
  const [token, setToken] = useState(localStorage.getItem('token'))

  function saveToken(t: string | null) {
    if (t) localStorage.setItem('token', t)
    else localStorage.removeItem('token')
    setToken(t)
  }

  return token ? <Chat token={token} onLogout={() => saveToken(null)} /> : <Login onLogin={saveToken} />
}
