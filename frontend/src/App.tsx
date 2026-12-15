import { useState } from 'react'
import { loadAuth, clearAuth, AuthState } from './api/client'
import LoginPage from './pages/LoginPage'
import SchedulePage from './pages/SchedulePage'
import ProfilePage from './pages/ProfilePage'
import VisitsPage from './pages/VisitsPage'
import SwapsPage from './pages/SwapsPage'
import StatsPage from './pages/StatsPage'

type Page = 'schedule' | 'profile' | 'visits' | 'swaps' | 'stats'

export default function App() {
  const [auth, setAuth] = useState<AuthState | null>(() => loadAuth())
  const [page, setPage] = useState<Page>('schedule')

  const handleLogout = () => {
    clearAuth()
    setAuth(null)
    setPage('schedule')
  }

  if (!auth) return <LoginPage onLogin={setAuth} />

  return (
    <>
      <nav className="app-nav">
        <button
          className={page === 'schedule' ? 'active' : ''}
          onClick={() => setPage('schedule')}
        >
          Расписание
        </button>
        <button
          className={page === 'profile' ? 'active' : ''}
          onClick={() => setPage('profile')}
        >
          Профиль
        </button>
        <button
          className={page === 'visits' ? 'active' : ''}
          onClick={() => setPage('visits')}
        >
          Смена
        </button>
        <button
          className={page === 'swaps' ? 'active' : ''}
          onClick={() => setPage('swaps')}
        >
          Обмены
        </button>
        <button
          className={page === 'stats' ? 'active' : ''}
          onClick={() => setPage('stats')}
        >
          Статистика
        </button>
      </nav>

      {page === 'schedule' && (
        <SchedulePage auth={auth} onLogout={handleLogout} />
      )}
      {page === 'profile' && <ProfilePage auth={auth} />}
      {page === 'visits' && <VisitsPage auth={auth} />}
      {page === 'swaps' && <SwapsPage auth={auth} />}
      {page === 'stats' && <StatsPage auth={auth} />}
    </>
  )
}