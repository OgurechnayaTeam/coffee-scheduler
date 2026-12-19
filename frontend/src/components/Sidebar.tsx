import { useState } from 'react'

const links = {
  schedule: 'Расписание', users: 'Пользователи', profile: 'Профиль',
  visits: 'Смена', swaps: 'Обмены', stats: 'Статистика',
}
export type Page = keyof typeof links

type SidebarProps = {
  currentPage: Page
  onLogout: () => void
  onNavigate: (page: Page) => void
}

export default function Sidebar({ currentPage, onNavigate, onLogout }: SidebarProps) {
  const [open, setOpen] = useState(false)
  function navigate(page: Page) {
    setOpen(false)
    onNavigate(page)
  }

  return (
    <aside className="schedule-sidebar" onKeyDown={e => {
      if (e.key === 'Escape') setOpen(false)
    }} onBlur={e => {
      if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false)
    }}>
      <div className="sidebar-logo">
        <img src="./coffee-cup.svg" alt="FamilyCoffee" className="sidebar-logo-icon" />
      </div>
      <div className="menu-anchor">
        <button className="sidebar-button" aria-label="Меню" aria-expanded={open}
                onClick={() => setOpen(!open)}>☰</button>
        {open && <nav className="sidebar-menu">
          {(Object.keys(links) as Page[]).map(page =>
            <button key={page} aria-current={page === currentPage ? 'page' : undefined}
                    onClick={() => navigate(page)}>{links[page]}</button>
          )}
        </nav>}
      </div>
      {(['schedule', 'users'] as const).map(page =>
        <button key={page} className={'sidebar-button' + (currentPage === page ? ' active' : '')}
                onClick={() => navigate(page)} aria-label={links[page]}>
          <img src={page === 'schedule' ? './coffee.svg' : './users.svg'} alt="" className="sidebar-icon" />
        </button>
      )}
      <button onClick={onLogout} className="sidebar-button logout" aria-label="Выход">
        <img src="./exit.svg" alt="" className="sidebar-icon" />
      </button>
    </aside>
  )
}
