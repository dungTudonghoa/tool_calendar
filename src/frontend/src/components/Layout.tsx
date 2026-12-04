import type { ReactNode } from 'react'
import {
  CalendarCheck2, ChevronRight, FolderKanban, LayoutDashboard, ListChecks,
  Settings2, ShieldCheck, Sparkles, X,
} from 'lucide-react'
import type { Notice } from '../hooks/useWorkspace'

export type Page = 'today' | 'goals' | 'events' | 'settings'
const navigation = [
  { id: 'today', label: 'Tổng quan hôm nay', icon: LayoutDashboard },
  { id: 'goals', label: 'Công việc lớn', icon: FolderKanban },
  { id: 'events', label: 'SMART cho sự kiện', icon: ListChecks },
  { id: 'settings', label: 'Kết nối & cài đặt', icon: Settings2 },
] as const

export function Layout({ page, onPage, connected, children, notice, dismiss }: {
  page: Page; onPage: (page: Page) => void; connected: boolean
  children: ReactNode; notice: Notice | null; dismiss: () => void
}) {
  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><CalendarCheck2 size={24} /></div>
        <div><strong>tool<span>calendar</span></strong><small>SMART WORKSPACE</small></div>
      </div>
      <div className="nav-label">KHÔNG GIAN LÀM VIỆC</div>
      <nav className="side-nav" aria-label="Điều hướng chính">
        {navigation.map(({ id, label, icon: Icon }) => <button key={id}
          className={'nav-item' + (page === id ? ' active' : '')}
          onClick={() => onPage(id)}><Icon size={18} /><span>{label}</span></button>)}
      </nav>
      <div className="sidebar-bottom">
        <div className="sidebar-note"><Sparkles size={21} />
          <b>Làm ít hơn. Tập trung hơn.</b>
          <p>Một việc lớn, bốn bước rõ ràng, kết quả có thể đo lường.</p></div>
        <div className="workspace-user"><span>TC</span>
          <div><b>My Workspace</b><small>Local-first · SMART planner</small></div></div>
      </div>
    </aside>
    <div className="shell-content">
      <header className="topbar"><div className="crumb">Không gian làm việc
        <ChevronRight size={15} /> <b>{navigation.find((n) => n.id === page)?.label}</b></div>
        <button className={'status-pill' + (connected ? ' online' : '')}
          onClick={() => onPage('settings')}>
          <span className="status-dot" />{connected ? 'Google Calendar đã kết nối' : 'Chưa kết nối Google'}
        </button>
      </header>
      <main className="content">{children}</main>
      <footer><span>© Tool Calendar · SMART Productivity</span>
        <span><ShieldCheck size={14} /> Local-first · UTC+7</span></footer>
    </div>
    {notice && <div className={'toast ' + notice.kind} role="status">
      <span>{notice.message}</span>
      <button aria-label="Đóng thông báo" onClick={dismiss}><X size={17} /></button>
    </div>}
  </div>
}
