import { useEffect, useState } from 'react'
import { api, AuthState, Shift, ShiftVisit } from '../api/client'

interface Props {
  auth: AuthState
}

function pad(n: number): string {
  return String(n).padStart(2, '0')
}

function toDateStr(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export default function VisitsPage({ auth }: Props) {
  const [todayShift, setTodayShift] = useState<Shift | null>(null)
  const [visits, setVisits] = useState<ShiftVisit[]>([])
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const today = toDateStr(new Date())

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const [shifts, myVisits] = await Promise.all([
        api.listShifts(today, today),
        api.listVisits(),
      ])
      setTodayShift(shifts.find(s => s.user === auth.userId) || null)
      setVisits(myVisits)
    } catch (e: any) {
      setError(e.message || 'Ошибка загрузки смены')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [auth.userId])

  const currentVisit = todayShift
    ? visits.find(v => v.shift === todayShift.id && !v.dend)
    : undefined

  const doneVisit = todayShift
    ? visits.find(v => v.shift === todayShift.id && v.dend)
    : undefined

  const handleCheckIn = async () => {
    setError('')
    setMessage('')
    try {
      const res = await api.checkIn()
      setMessage(
        `Вы отметились. Статус: ${res.status}, опоздание: ${res.late_minutes} мин.`,
      )
      await load()
    } catch (e: any) {
      setError(e.message || 'Ошибка отметки')
    }
  }

  const handleCheckOut = async (visitId: number) => {
    setError('')
    setMessage('')
    try {
      const res = await api.checkOut(visitId)
      setMessage(`Смена завершена. Отработано часов: ${res.worked_hours}`)
      await load()
    } catch (e: any) {
      setError(e.message || 'Ошибка завершения смены')
    }
  }

  return (
    <div className="schedule-page">
      <header className="header">
        <h1>Моя смена сегодня</h1>
      </header>

      {loading ? (
        <div className="loading">Загрузка…</div>
      ) : error ? (
        <div className="error">{error}</div>
      ) : !todayShift ? (
        <div className="empty">У вас нет смены на сегодня</div>
      ) : (
        <div className="shift-card">
          <div className="name">Смена на {todayShift.date_shift}</div>
          <div className="time">
            {new Date(todayShift.dbegin).toLocaleTimeString('ru-RU', {
              hour: '2-digit',
              minute: '2-digit',
            })}
            {' — '}
            {new Date(todayShift.dend).toLocaleTimeString('ru-RU', {
              hour: '2-digit',
              minute: '2-digit',
            })}
          </div>

          {doneVisit ? (
            <div>
              Смена завершена. Опоздание: {doneVisit.late_minutes} мин.
            </div>
          ) : currentVisit ? (
            <div className="actions">
              <button onClick={() => handleCheckOut(currentVisit.id)}>
                Завершить смену
              </button>
            </div>
          ) : (
            <div className="actions">
              <button onClick={handleCheckIn}>Я пришёл на смену</button>
            </div>
          )}
        </div>
      )}

      {message && <div className="totals">{message}</div>}
    </div>
  )
}