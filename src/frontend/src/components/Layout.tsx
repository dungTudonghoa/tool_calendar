import type { ReactNode } from 'react'
import { CalendarCheck2, ExternalLink, X } from 'lucide-react'
import type { Notice } from '../hooks/useWorkspace'

export function Layout({ connected, sheetUrl, children, notice, dismiss }: {
  connected: boolean; sheetUrl: string | null; children: ReactNode
  notice: Notice | null; dismiss: () => void
}) {
  return <div className="app-shell simple-shell">
    <div className="shell-content">
      <header className="topbar simple-topbar">
        <div className="simple-brand">
          <span className="brand-mark"><CalendarCheck2 size={22} /></span>
          <div><strong>tool<span>calendar</span></strong>
            <small>TRỢ LÝ GOOGLE CALENDAR</small></div>
        </div>
        <div className="top-actions">
          <a className="external-link" href="https://calendar.google.com/calendar/u/0/r"
            target="_blank" rel="noopener noreferrer">Google Calendar <ExternalLink size={14} /></a>
          <a className="external-link" href={sheetUrl || 'https://sheets.google.com'}
            target="_blank" rel="noopener noreferrer">Google Sheets <ExternalLink size={14} /></a>
          {connected ? <span className="status-pill online"><span className="status-dot" />
            Đã kết nối</span> : <a className="btn primary" href="http://127.0.0.1:8000/api/auth/connect">
            Kết nối Google</a>}
        </div>
      </header>
      <main className="content simple-content">{children}</main>
      <footer><span>Tool Calendar · Trợ lý gợi ý, không thay thế Google Calendar/Sheets</span>
        <span>Dữ liệu xử lý trên máy cá nhân · UTC+7</span></footer>
    </div>
    {notice && <div className={'toast ' + notice.kind} role="status">
      <span>{notice.message}</span>
      <button aria-label="Đóng thông báo" onClick={dismiss}><X size={17} /></button>
    </div>}
  </div>
}
