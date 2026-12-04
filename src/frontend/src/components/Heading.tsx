import type { ReactNode } from 'react'
export function Heading({ eyebrow, title, description, action }: {
  eyebrow: string; title: string; description: string; action?: ReactNode
}) {
  return <div className="page-heading">
    <div><span className="eyebrow">━ &nbsp;{eyebrow.toUpperCase()}</span>
      <h1>{title}<span className="accent">.</span></h1><p>{description}</p></div>
    {action}
  </div>
}
export function Empty({ title, description, action }: {
  title: string; description: string; action?: ReactNode
}) {
  return <div className="empty-state">
    <div className="empty-symbol">✦</div><h3>{title}</h3><p>{description}</p>{action}
  </div>
}
