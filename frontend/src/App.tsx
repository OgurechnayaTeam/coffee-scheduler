import { useEffect, useState } from 'react'
import { api, loadAuth, saveAuth, clearAuth, AuthState } from './api/client'
import LoginPage from './pages/LoginPage'
import SchedulePage from './pages/SchedulePage'
import UsersPage from './pages/UsersPage'
import ProfilePage from './pages/ProfilePage'
import VisitsPage from './pages/VisitsPage'
import SwapsPage from './pages/SwapsPage'
import StatsPage from './pages/StatsPage'
import Sidebar, { Page } from './components/Sidebar'
import './pages/SchedulePage.css'
import './pages/Features.css'

export default function App() {
  const [auth, setAuth] = useState<AuthState | null>(loadAuth)
  const [page, setPage] = useState<Page>('schedule')
  const [restoring, setRestoring] = useState(() => !auth && !!sessionStorage.getItem('schedulerToken'))

  useEffect(() => {
    // Sessions created before role and user ID were stored locally.
    const token = sessionStorage.getItem('schedulerToken')
    if (!restoring || !token) return
    let active = true
    api.me().then(user => {
      if (!active) return
      saveAuth({ token, role: user.role, user_id: user.id })
      setAuth(loadAuth())
    }).catch(() => {
      if (active) clearAuth()
    }).finally(() => {
      if (active) setRestoring(false)
    })
    return () => { active = false }
  }, [restoring])

  function logout() {
    clearAuth()
    setAuth(null)
    setPage('schedule')
  }

  if (restoring) return <main className="login-page">Загрузка…</main>
  if (!auth) return <LoginPage onLogin={setAuth} />

  return (
    <div className="schedule-page">
      <Sidebar currentPage={page} onNavigate={setPage} onLogout={logout} />
      {page === 'schedule' && <SchedulePage auth={auth} onNavigate={setPage} />}
      {page === 'users' && <UsersPage auth={auth} onLogout={logout} />}
      {page === 'profile' && <ProfilePage auth={auth} />}
      {page === 'visits' && <VisitsPage auth={auth} />}
      {page === 'swaps' && <SwapsPage auth={auth} />}
      {page === 'stats' && <StatsPage auth={auth} />}
    </div>
  )
}
