import { useEffect, useState } from 'react'
import { api, AuthState, Shift, ShiftVisit } from '../api/client'

const clock = new Intl.DateTimeFormat('ru-RU', {
  hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Moscow',
})

export default function VisitsPage({ auth }: { auth: AuthState }) {
  const [shifts, setShifts] = useState<Shift[]>([])
  const [visits, setVisits] = useState<ShiftVisit[]>([])
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  async function load() {
    const today = new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Moscow' })
    const [schedule, records] = await Promise.all([api.listShifts(today, today), api.listVisits()])
    setShifts(schedule.filter(s => s.user === auth.userId && s.is_published))
    setVisits(records.filter(v => v.user === auth.userId))
  }

  useEffect(() => {
    load().catch(() => setError('Ошибка загрузки смены')).finally(() => setLoading(false))
  }, [auth.userId])

  async function record(shift: Shift, visit?: ShiftVisit) {
    setLoading(true)
    setError('')
    setMessage('')
    try {
      if (visit) {
        const result = await api.checkOut(visit.id)
        setMessage(`Смена завершена. Отработано часов: ${result.worked_hours}`)
      } else {
        const result = await api.checkIn(shift.id)
        setMessage(`Вы отметились. Опоздание: ${result.late_minutes} мин.`)
      }
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ошибка отметки')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="feature-page">
      <h1>Моя смена сегодня</h1>
      {error && <div className="error">{error}</div>}
      {loading ? <div>Загрузка…</div> : shifts.length === 0 && !error &&
        <div className="empty">У вас нет смены на сегодня</div>}
      {shifts.map(s => {
        const visit = visits.find(v => v.shift === s.id)
        return <div key={s.id} className="shift-card">
          <div className="name">Смена на {s.date_shift}</div>
          <div>{clock.format(new Date(s.dbegin))} — {clock.format(new Date(s.dend))}</div>
          {visit?.status === 'absent' ? <div>Отмечена неявка</div>
            : visit?.dend ? <div>Смена завершена. Опоздание: {visit.late_minutes} мин.</div>
            : <button disabled={loading} onClick={() => record(s, visit)}>
                {visit ? 'Завершить смену' : 'Я пришёл на смену'}
              </button>}
        </div>
      })}
      {message && <div role="status">{message}</div>}
    </div>
  )
}
