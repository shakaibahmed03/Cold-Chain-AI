import type { ReactNode } from 'react'
import { ClipboardList, LogOut, MessageSquare, Plus, Snowflake, type LucideIcon } from 'lucide-react'

type Page = 'chat' | 'audit'

// App shell: sidebar on the left (brand, new chat, navigation, user), page content on the right
export default function Layout({ user, role, page, onNavigate, onNewChat, onLogout, children }: {
  user: string
  role: string
  page: Page
  onNavigate: (page: Page) => void
  onNewChat: () => void
  onLogout: () => void
  children: ReactNode
}) {
  // One sidebar link, highlighted when it's the current page
  const navItem = (target: Page, label: string, Icon: LucideIcon) => (
    <button
      onClick={() => onNavigate(target)}
      className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm transition ${
        page === target ? 'bg-slate-100 text-slate-900' : 'text-slate-500 hover:bg-slate-100 hover:text-slate-900'
      }`}
    >
      <Icon size={16} /> {label}
    </button>
  )

  return (
    <div className="flex h-screen bg-slate-50 text-slate-900">
      <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white p-4">
        <div className="mb-6 flex items-center gap-2 px-2">
          <div className="grid size-8 place-items-center rounded-lg bg-sky-100 text-sky-600"><Snowflake size={18} /></div>
          <span className="font-semibold tracking-tight">ColdChain AI</span>
        </div>

        <button onClick={onNewChat} className="mb-4 flex items-center justify-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-sm transition hover:border-slate-400 hover:bg-slate-100">
          <Plus size={16} /> New chat
        </button>

        <nav className="space-y-1">
          {navItem('chat', 'Dispatch console', MessageSquare)}
          {/* Admins only; the server also blocks non-admins with 403 */}
          {role === 'admin' && navItem('audit', 'Audit log', ClipboardList)}
        </nav>

        <div className="mt-auto border-t border-slate-200 pt-4">
          <div className="mb-3 flex items-center gap-3 px-2">
            <div className="grid size-8 place-items-center rounded-full bg-slate-200 text-sm font-medium uppercase">{user[0]}</div>
            <div>
              <p className="text-sm font-medium">{user}</p>
              <span className="rounded bg-sky-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-sky-600">{role}</span>
            </div>
          </div>
          <button onClick={onLogout} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-slate-500 transition hover:bg-slate-100 hover:text-slate-900">
            <LogOut size={16} /> Log out
          </button>
        </div>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">{children}</main>
    </div>
  )
}
