import { useEffect, useMemo, useState, FormEvent } from 'react'
import {
  api,
  AuthState,
  availableForShifts,
  MANAGER_ROLE,
  Shift,
  ShiftSwapRequest,
  User,
} from '../api/client'

interface Props {
  auth: AuthState
}

function pad(n: number): string {
  return String(n).padStart(2, '0')
}

function toDateStr(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

const STATUS_LABELS: Record<string, string> = {
  pending_colleague: 'Ожидает коллегу',
  pending_manager: 'Ожидает управляющего',
  pending: 'Ожидает',
  approved: 'Согласовано',
  rejected: 'Отклонено',
}

export default function SwapsPage({ auth }: Props) {
  const [shifts, setShifts] = useState<Shift[]>([])
  const [users, setUsers] = useState<User[]>([])
  const [requests, setRequests] = useState<ShiftSwapRequest[]>([])
  const [selectedShift, setSelectedShift] = useState<number>(0)
  const [offeredTo, setOfferedTo] = useState<number>(0)
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)

  const isManager = auth.role === MANAGER_ROLE

  const from = toDateStr(new Date(Date.now() - 7 * 86400000))
  const to = toDateStr(new Date(Date.now() + 30 * 86400000))

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const [sh, us, rq] = await Promise.all([
        api.listShifts(from, to),
        api.listUsers(),
        api.listSwapRequests(),
      ])
      setShifts(sh)
      setUsers(us)
      setRequests(rq)
    } catch (e: any) {
      setError(e.message || 'Ошибка загрузки обменов')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const shiftsById = useMemo(() => {
    const m: Record<number, Shift> = {}
    shifts.forEach(s => {
      m[s.id] = s
    })
    return m
  }, [shifts])

  const usersById = useMemo(() => {
    const m: Record<number, User> = {}
    users.forEach(u => {
      m[u.id] = u
    })
    return m
  }, [users])

  const myShifts = shifts.filter(s => s.user === auth.userId && s.is_published)

  const userName = (id: number) => {
    const u = usersById[id]
    if (!u) return `#${id}`
    return [u.fam, u.name, u.otch].filter(Boolean).join(' ')
  }

  const createRequest = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setMessage('')
    if (!selectedShift || !offeredTo) {
      setError('Выберите смену и коллегу')
      return
    }
    try {
      await api.createSwapRequest({
        shift: selectedShift,
        offered_to: offeredTo,
        reason,
      })
      setMessage('Запрос отправлен коллеге')
      setSelectedShift(0)
      setOfferedTo(0)
      setReason('')
      await load()
    } catch (err: any) {
      setError(err.message || 'Не удалось создать запрос')
    }
  }

  const act = async (fn: () => Promise<any>, okText: string) => {
    setError('')
    setMessage('')
    try {
      await fn()
      setMessage(okText)
      await load()
    } catch (e: any) {
      setError(e.message || 'Ошибка операции')
    }
  }

  return (
    <div className="feature-page">
      <header className="header">
        <h1>Обмен сменами</h1>
      </header>

      {error && <div className="error">{error}</div>}
      {message && <div className="totals">{message}</div>}

      <h2>Новый запрос</h2>
      {myShifts.length === 0 ? (
        <div className="empty">У вас нет доступных смен для обмена</div>
      ) : (
        <form className="feature-form" onSubmit={createRequest} style={{ maxWidth: 500 }}>
          <label>
            Моя смена
            <select
              value={selectedShift}
              onChange={e => setSelectedShift(Number(e.target.value))}
            >
              <option value={0}>— выберите —</option>
              {myShifts.map(s => (
                <option key={s.id} value={s.id}>
                  {s.date_shift} {new Date(s.dbegin).toLocaleTimeString('ru-RU', {
                    timeZone: 'Europe/Moscow', hour: '2-digit',
                    minute: '2-digit',
                  })}
                  –
                  {new Date(s.dend).toLocaleTimeString('ru-RU', {
                    timeZone: 'Europe/Moscow', hour: '2-digit',
                    minute: '2-digit',
                  })}
                </option>
              ))}
            </select>
          </label>

          <label>
            Кому предложить
            <select
              value={offeredTo}
              onChange={e => setOfferedTo(Number(e.target.value))}
            >
              <option value={0}>— выберите —</option>
              {users
                .filter(u => u.id !== auth.userId && u.role !== MANAGER_ROLE && availableForShifts(u))
                .map(u => (
                  <option key={u.id} value={u.id}>
                    {userName(u.id)}
                  </option>
                ))}
            </select>
          </label>

          <label>
            Причина / комментарий
            <input
              value={reason}
              onChange={e => setReason(e.target.value)}
              maxLength={300}
            />
          </label>

          <div className="modal-actions">
            <button type="submit">Отправить запрос</button>
          </div>
        </form>
      )}

      <h2>Запросы</h2>
      {loading ? (
        <div className="loading">Загрузка…</div>
      ) : requests.length === 0 ? (
        <div className="empty">Запросов пока нет</div>
      ) : (
        <div className="wishes-list">
          {requests.map(r => {
            const shift = shiftsById[r.shift]
            const canAccept =
              r.status === 'pending_colleague' && r.offered_to === auth.userId
            const canManager =
              isManager && ['pending_manager', 'pending'].includes(r.status)
            const canReject =
              r.offered_to === auth.userId ||
              r.requested_by === auth.userId ||
              isManager

            return (
              <div key={r.id} className="shift-card">
                <div className="name">
                  {userName(r.requested_by)} → {userName(r.offered_to)}
                </div>
                <div>
                  Смена: {shift ? `${shift.date_shift} #${shift.id}` : `#${r.shift}`}
                </div>
                <div>Причина: {r.reason || '—'}</div>
                <div>Статус: {STATUS_LABELS[r.status] || r.status}</div>
                <div className="actions">
                  {canAccept && (
                    <button
                      onClick={() =>
                        act(() => api.acceptSwap(r.id), 'Вы согласились на обмен')
                      }
                    >
                      Принять
                    </button>
                  )}
                  {canManager && (
                    <button
                      onClick={() =>
                        act(() => api.approveSwap(r.id), 'Обмен одобрен')
                      }
                    >
                      Одобрить
                    </button>
                  )}
                  {canReject && !['approved', 'rejected'].includes(r.status) && (
                    <button
                      onClick={() =>
                        act(() => api.rejectSwap(r.id), 'Запрос отклонён')
                      }
                    >
                      Отклонить
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
