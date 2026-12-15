import { useState, FormEvent } from 'react'
import { api, saveAuth, AuthState } from '../api/client'

interface Props { onLogin: (auth: AuthState) => void }

export default function LoginPage({ onLogin }: Props) {
  const [login, setLogin] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const resp = await api.login(login, password)
      saveAuth(resp)
      onLogin({ token: resp.token, role: resp.role, userId: resp.user_id })
    } catch (err: any) {
      setError(err.detail?.error || 'Ошибка входа')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-page">
      <form onSubmit={submit} className="login-form">
        <h1>Coffee Scheduler</h1>
        <label>
          Логин
          <input value={login} onChange={e => setLogin(e.target.value)}
                 autoComplete="username" required />
        </label>
        <label>
          Пароль
          <input type="password" value={password} onChange={e => setPassword(e.target.value)}
                 autoComplete="current-password" required />
        </label>
        {error && <div className="error">{error}</div>}
        <button type="submit" disabled={loading}>{loading ? 'Вход…' : 'Войти'}</button>
      </form>
    </div>
  )
}