import { CalendarDays, CheckCircle2, RefreshCw, ShieldCheck } from 'lucide-react'
import type { CalendarInfo } from '../api'
import { Heading } from '../components/Heading'

export function SettingsPage({ connected, calendars, aiAvailable, refresh }: {
  connected: boolean; calendars: CalendarInfo[]; aiAvailable: boolean; refresh: () => void
}) {
  return <>
    <Heading eyebrow="Thiết lập hệ thống" title="Kết nối & cài đặt"
      description="Lịch, bảo mật và cấu hình cho không gian làm việc cá nhân." />
    <div className="dashboard-grid">
      <section className="panel"><div className="panel-intro">
        <span className="eyebrow">KẾT NỐI</span><h2>Google Calendar</h2>
        <p>{connected ? 'Đã kết nối với tài khoản Google.' : 'Đăng nhập để xem và ghi các sự kiện.'}</p></div>
        {!connected ? <button className="btn primary" onClick={() =>
          window.location.assign('http://127.0.0.1:8000/api/auth/connect')}>
          <CalendarDays size={17} /> Kết nối Google</button> :
          <><div className="settings-calendars">{calendars.map((item) =>
            <div key={item.id} className="settings-calendar">
              <span className="calendar-dot" style={{ background: item.color }} />
              <strong>{item.name}</strong><small>{item.writable ? 'Có quyền ghi' : 'Chỉ đọc'}</small>
            </div>)}</div><button className="btn light" onClick={refresh}>
            <RefreshCw size={16} /> Làm mới danh sách</button></>}
      </section>
      <section className="panel"><div className="panel-intro">
        <span className="eyebrow">AN TOÀN & PHẠM VI</span><h2>Dữ liệu của bạn</h2>
        <p>Token được lưu tại máy chạy Python, không đưa lên GitHub.</p></div>
        <div className="privacy-list">
          <p><ShieldCheck size={17} /> Chỉ ghi vào Calendar sau khi bạn xác nhận.</p>
          <p><CheckCircle2 size={17} /> Bốn TODO là văn bản trong description.</p>
          <p><CheckCircle2 size={17} /> Mặc định không cần AI API key.</p>
          <p><CheckCircle2 size={17} /> {aiAvailable ? 'AI đã cấu hình; có thể bật.' : 'AI chưa cấu hình; mẫu SMART vẫn hoạt động.'}</p>
        </div><div className="privacy-footnote">
          Dự án chỉ hỗ trợ chạy trên máy tin cậy, chưa có xác thực để mở Internet.</div>
      </section>
    </div>
  </>
}
