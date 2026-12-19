import { useEffect, useState } from 'react'
import {
  api,
  AuthState,
  Branch,
  downloadHoursCsv,
  MANAGER_ROLE,
} from '../api/client'

interface Props {
  auth: AuthState
}

interface StatRow {
  user_id: number
  user: string
  branch: string | null
  planned_minutes: number
  actual_minutes: number
  late_minutes: number
  overtime_minutes: number
  absences: number
}

interface StatsResponse {
  rows: StatRow[]
  totals: Record<string, number>
}

function pad(n: number): string {
  return String(n).padStart(2, '0')
}

function toDateStr(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function fmtMinutes(mins: number): string {
  const h = Math.floor(mins / 60)
  const m = Math.round(mins % 60)
  return `${h} ч ${pad(m)} мин`
}

export default function StatsPage({ auth }: Props) {
  const [fromDate, setFromDate] = useState(() =>
    toDateStr(new Date(Date.now() - 7 * 86400000)),
  )
  const [toDate, setToDate] = useState(() => toDateStr(new Date()))
  const [branches, setBranches] = useState<Branch[]>([])
  const [branchId, setBranchId] = useState<number | null>(null)
  const [stats, setStats] = useState<StatsResponse | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const isManager = auth.role === MANAGER_ROLE

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await api.hoursStats({
        fromDate,
        toDate,
        branchId: branchId ?? undefined,
      })
      setStats(res)
    } catch (e: any) {
      setError(e.message || 'Ошибка загрузки статистики')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (isManager) {
      api.listBranches(true).then(setBranches).catch(() => setBranches([]))
    }
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <div className="feature-page">
      <header className="header">
        <h1>Статистика часов</h1>
      </header>

      <div className="controls">
        <label>
          С
          <input
            type="date"
            value={fromDate}
            onChange={e => setFromDate(e.target.value)}
          />
        </label>
        <label>
          По
          <input
            type="date"
            value={toDate}
            onChange={e => setToDate(e.target.value)}
          />
        </label>

        {isManager && (
          <select
            value={branchId ?? ''}
            onChange={e =>
              setBranchId(e.target.value ? Number(e.target.value) : null)
            }
          >
            <option value="">Все кофейни</option>
            {branches.map(b => (
              <option key={b.id} value={b.id}>
                {b.name}
              </option>
            ))}
          </select>
        )}

        <button onClick={load}>Показать</button>
        <button
          onClick={() =>
            downloadHoursCsv({
              fromDate,
              toDate,
              branchId: branchId ?? undefined,
              userId: isManager ? undefined : auth.userId,
            }).catch((e: any) => setError(e.message))
          }
        >
          Скачать CSV
        </button>
      </div>

      {error && <div className="error">{error}</div>}

      {loading ? (
        <div className="loading">Загрузка…</div>
      ) : !stats ? null : (
        <>
          <div className="table-wrapper">
            <table className="feature-table stats-table">
              <thead>
                <tr>
                  <th>Сотрудник</th>
                  <th>Кофейня</th>
                  <th>План</th>
                  <th>Факт</th>
                  <th>Опоздания, мин</th>
                  <th>Переработка</th>
                  <th>Неявки</th>
                </tr>
              </thead>
              <tbody>
                {stats.rows.map(r => (
                  <tr key={r.user_id}>
                    <td data-label="Сотрудник">{r.user}</td>
                    <td data-label="Кофейня">{r.branch || '—'}</td>
                    <td data-label="План">{fmtMinutes(r.planned_minutes)}</td>
                    <td data-label="Факт">{fmtMinutes(r.actual_minutes)}</td>
                    <td data-label="Опоздания, мин">{r.late_minutes}</td>
                    <td data-label="Переработка">{fmtMinutes(r.overtime_minutes)}</td>
                    <td data-label="Неявки">{r.absences}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="totals">
            Итого: план {fmtMinutes(stats.totals.planned_minutes || 0)}, факт{' '}
            {fmtMinutes(stats.totals.actual_minutes || 0)}, опоздания{' '}
            {stats.totals.late_minutes || 0} мин, неявки{' '}
            {stats.totals.absences || 0}
          </div>
        </>
      )}
    </div>
  )
}