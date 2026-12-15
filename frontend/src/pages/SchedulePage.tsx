import { useEffect, useMemo, useState, FormEvent } from 'react'
import {
  api,
  Branch,
  Notice,
  Shift,
  ShiftWish,
  User,
  AuthState,
  MANAGER_ROLE,
  ROLE_LABELS,
} from '../api/client'

interface Props {
  auth: AuthState
  onLogout: () => void
}

const TZ = 'Europe/Moscow'

function pad(n: number): string {
  return String(n).padStart(2, '0')
}

function toDateStr(d: Date): string {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function parseLocalDate(value: string): Date {
  const [y, m, d] = value.split('-').map(Number)
  return new Date(y, (m || 1) - 1, d || 1, 0, 0, 0, 0)
}

function startOfWeek(date: Date): Date {
  const d = new Date(date)
  const day = d.getDay()
  const diff = day === 0 ? -6 : 1 - day
  d.setDate(d.getDate() + diff)
  d.setHours(0, 0, 0, 0)
  return d
}

function addDays(date: Date, days: number): Date {
  const d = new Date(date)
  d.setDate(d.getDate() + days)
  return d
}

function toMoscowIso(date: string, time: string): string {
  return new Date(`${date}T${time}:00+03:00`).toISOString()
}

function formatTime(iso: string): string {
  try {
    return new Intl.DateTimeFormat('ru-RU', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      timeZone: TZ,
    }).format(new Date(iso))
  } catch {
    return iso.slice(11, 16)
  }
}

function extractTime(iso: string): string {
  try {
    const parts = new Intl.DateTimeFormat('ru-RU', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      timeZone: TZ,
    }).formatToParts(new Date(iso))
    const h = parts.find(p => p.type === 'hour')?.value ?? '00'
    const m = parts.find(p => p.type === 'minute')?.value ?? '00'
    return `${h}:${m}`
  } catch {
    return iso.slice(11, 16)
  }
}

function overlaps(a: Shift, b: Shift): boolean {
  // Касание (конец одной = начало другой) пересечением не считается
  return new Date(a.dbegin) < new Date(b.dend) && new Date(b.dbegin) < new Date(a.dend)
}

function errorText(err: any): string {
  const d = err?.detail
  if (!d) return err?.message || 'Произошла ошибка'
  if (typeof d === 'string') return d
  if (Array.isArray(d)) return d.join(' ')
  if (typeof d === 'object') {
    const messages: string[] = []
    for (const [k, v] of Object.entries(d)) {
      const val = Array.isArray(v) ? v.join(' ') : String(v)
      if (k === 'non_field_errors' || k === 'detail' || k === 'error') {
        messages.push(val)
      } else {
        messages.push(`${k}: ${val}`)
      }
    }
    return messages.join('; ')
  }
  return JSON.stringify(d)
}

export default function SchedulePage({ auth, onLogout }: Props) {
  const [weekStart, setWeekStart] = useState<Date>(() => startOfWeek(new Date()))
  const [branches, setBranches] = useState<Branch[]>([])
  const [selectedBranchId, setSelectedBranchId] = useState<number | null>(null)

  const [shifts, setShifts] = useState<Shift[]>([])
  const [users, setUsers] = useState<User[]>([])
  const [tab, setTab] = useState<'general' | 'personal'>('general')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  // Уведомления
  const [unreadCount, setUnreadCount] = useState(0)
  const [showNoticesModal, setShowNoticesModal] = useState(false)
  const [notices, setNotices] = useState<Notice[]>([])
  const [noticesError, setNoticesError] = useState('')

  // Форма смены
  const [showShiftModal, setShowShiftModal] = useState(false)
  const [editingShift, setEditingShift] = useState<Shift | null>(null)
  const [formUser, setFormUser] = useState<number>(0)
  const [formBranch, setFormBranch] = useState<number>(0)
  const [formDate, setFormDate] = useState<string>('')
  const [formStart, setFormStart] = useState<string>('09:00')
  const [formEnd, setFormEnd] = useState<string>('15:00')
  const [formError, setFormError] = useState<string>('')
  const [savingShift, setSavingShift] = useState(false)
  const [wishHint, setWishHint] = useState<ShiftWish[]>([])

  // Форма пожелания
  const [showWishModal, setShowWishModal] = useState(false)
  const [wishDate, setWishDate] = useState<string>(() => toDateStr(new Date()))
  const [wishComment, setWishComment] = useState('')
  const [wishError, setWishError] = useState('')
  const [savingWish, setSavingWish] = useState(false)

  // Пожелания для управления (управляющий)
  const [showWishesManageModal, setShowWishesManageModal] = useState(false)
  const [allWishes, setAllWishes] = useState<ShiftWish[]>([])
  const [wishesManageError, setWishesManageError] = useState('')
  const [loadingWishes, setLoadingWishes] = useState(false)

  const isManager = auth.role === MANAGER_ROLE
  const weekFrom = toDateStr(weekStart)
  const weekTo = toDateStr(addDays(weekStart, 6))

  const usersById = useMemo(() => {
    const m: Record<number, User> = {}
    users.forEach(u => {
      m[u.id] = u
    })
    return m
  }, [users])

  const userName = (id: number) => {
    const u = usersById[id]
    if (!u) return `#${id}`
    return [u.fam, u.name, u.otch].filter(Boolean).join(' ')
  }

  const userLabel = (id: number) => {
    const u = usersById[id]
    if (!u) return `#${id}`
    const role = ROLE_LABELS[u.role] || ''
    return role ? `${userName(id)} (${role})` : userName(id)
  }

  const refreshUnread = async () => {
    try {
      const res = await api.unreadNotices()
      setUnreadCount(res.unread)
    } catch {
      // тихо игнорируем, чтобы не ломать экран
    }
  }

  const loadBranches = async () => {
    try {
      const list = await api.listBranches(true)
      setBranches(list)
    } catch {
      setBranches([])
    }
  }

  const loadData = async () => {
    setLoading(true)
    setError('')
    try {
      const [sh, us] = await Promise.all([
        api.listShifts(weekFrom, weekTo, selectedBranchId ?? undefined),
        api.listUsers(selectedBranchId ?? undefined),
      ])
      setShifts(sh)
      setUsers(us)
    } catch (err: any) {
      setError(errorText(err) || 'Не удалось загрузить расписание')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadBranches()
    refreshUnread()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    loadData()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [weekFrom, weekTo, selectedBranchId])

  const days = useMemo(
    () => Array.from({ length: 7 }, (_, i) => addDays(weekStart, i)),
    [weekStart],
  )

  const visibleShifts = useMemo(() => {
    if (tab === 'personal') {
      return shifts.filter(s => s.user === auth.userId)
    }
    return shifts
  }, [shifts, tab, auth.userId])

  const colleagueNames = useMemo(() => {
    const res: Record<number, string[]> = {}
    const publishedOthers = shifts.filter(
      s => s.is_published && s.user !== auth.userId,
    )
    for (const s of visibleShifts) {
      const names = new Set<string>()
      for (const o of publishedOthers) {
        if (overlaps(s, o)) names.add(userName(o.user))
      }
      res[s.id] = Array.from(names)
    }
    return res
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visibleShifts, shifts, auth.userId, usersById])

  const totals = useMemo(() => {
    let mins = 0
    for (const s of visibleShifts) {
      const diff = (new Date(s.dend).getTime() - new Date(s.dbegin).getTime()) / 60000
      if (diff > 0) mins += diff
    }
    const totalMins = Math.round(mins)
    return {
      count: visibleShifts.length,
      hours: Math.floor(totalMins / 60),
      minutes: totalMins % 60,
    }
  }, [visibleShifts])

  // Подсказка пожеланий выбранного сотрудника на дату
  useEffect(() => {
    if (!showShiftModal || !formUser || !formDate) {
      setWishHint([])
      return
    }
    let cancelled = false
    api
      .listWishes({
        userId: formUser,
        leaveDate: formDate,
        branchId: selectedBranchId ?? undefined,
      })
      .then(list => {
        if (!cancelled) setWishHint(list)
      })
      .catch(() => {
        if (!cancelled) setWishHint([])
      })
    return () => {
      cancelled = true
    }
  }, [showShiftModal, formUser, formDate, selectedBranchId])

  const openNewShift = (date?: string) => {
    const candidates = users.filter(u => u.role !== MANAGER_ROLE)
    const firstEmployee = candidates[0] || users[0]
    setEditingShift(null)
    setFormUser(firstEmployee?.id || 0)
    setFormBranch(firstEmployee?.branch || selectedBranchId || 0)
    setFormDate(date || weekFrom)
    setFormStart('09:00')
    setFormEnd('15:00')
    setFormError('')
    setWishHint([])
    setShowShiftModal(true)
  }

  const openEditShift = (shift: Shift) => {
    setEditingShift(shift)
    setFormUser(shift.user)
    setFormBranch(shift.branch || selectedBranchId || 0)
    setFormDate(shift.date_shift)
    setFormStart(extractTime(shift.dbegin))
    setFormEnd(extractTime(shift.dend))
    setFormError('')
    setWishHint([])
    setShowShiftModal(true)
  }

  const saveShift = async (e: FormEvent) => {
    e.preventDefault()
    setFormError('')
    if (!formUser) {
      setFormError('Выберите сотрудника')
      return
    }
    if (!formDate || !formStart || !formEnd) {
      setFormError('Заполните дату и время')
      return
    }
    const dbegin = toMoscowIso(formDate, formStart)
    const dend = toMoscowIso(formDate, formEnd)
    if (new Date(dend) <= new Date(dbegin)) {
      setFormError('Конец смены должен быть позже начала.')
      return
    }
    setSavingShift(true)
    try {
      const payload: Partial<Shift> = {
        user: formUser,
        date_shift: formDate,
        dbegin,
        dend,
        branch: formBranch || null,
      }
      if (editingShift) {
        await api.updateShift(editingShift.id, payload)
      } else {
        await api.createShift(payload)
      }
      setShowShiftModal(false)
      await loadData()
    } catch (err: any) {
      setFormError(errorText(err))
    } finally {
      setSavingShift(false)
    }
  }

  const publishShift = async (shift: Shift) => {
    try {
      await api.updateShift(shift.id, { is_published: true })
      await loadData()
      refreshUnread()
    } catch (err: any) {
      setError(errorText(err))
    }
  }

  const markAbsent = async (shift: Shift) => {
    if (!window.confirm('Отметить сотрудника как не явившегося на смену?')) return
    try {
      await api.markAbsent(shift.id)
      await loadData()
      refreshUnread()
    } catch (err: any) {
      setError(errorText(err))
    }
  }

  const deleteShift = async (shift: Shift) => {
    if (!window.confirm('Удалить смену?')) return
    try {
      await api.deleteShift(shift.id)
      await loadData()
      refreshUnread()
    } catch (err: any) {
      setError(errorText(err))
    }
  }

  const submitWish = async (e: FormEvent) => {
    e.preventDefault()
    setWishError('')
    if (!wishDate) {
      setWishError('Укажите дату')
      return
    }
    if (wishComment.length > 100) {
      setWishError('Комментарий должен быть не длиннее 100 символов')
      return
    }
    setSavingWish(true)
    try {
      await api.createWish({ leave_date: wishDate, comment: wishComment })
      setShowWishModal(false)
      setWishComment('')
    } catch (err: any) {
      setWishError(errorText(err))
    } finally {
      setSavingWish(false)
    }
  }

  const openWishesManage = async () => {
    setShowWishesManageModal(true)
    setWishesManageError('')
    setLoadingWishes(true)
    try {
      const list = await api.listWishes({
        branchId: selectedBranchId ?? undefined,
      })
      setAllWishes(list)
    } catch (err: any) {
      setWishesManageError(errorText(err) || 'Не удалось загрузить пожелания')
    } finally {
      setLoadingWishes(false)
    }
  }

  const toggleWishCheck = async (wish: ShiftWish) => {
    try {
      const updated = await api.toggleWishCheck(wish.id)
      setAllWishes(prev =>
        prev.map(w => (w.id === updated.id ? updated : w)),
      )
      refreshUnread()
    } catch (err: any) {
      setWishesManageError(errorText(err))
    }
  }

  const openNotices = async () => {
    setShowNoticesModal(true)
    setNoticesError('')
    try {
      const list = await api.listNotices()
      setNotices(list)
    } catch (err: any) {
      setNoticesError(errorText(err) || 'Не удалось загрузить уведомления')
    }
  }

  const markNoticeRead = async (notice: Notice) => {
    if (notice.status) return
    try {
      const updated = await api.markNoticeRead(notice.id)
      setNotices(prev =>
        prev.map(n => (n.id === updated.id ? updated : n)),
      )
      refreshUnread()
    } catch {
      // ignore
    }
  }

  const handleDatePick = (value: string) => {
    if (!value) return
    setWeekStart(startOfWeek(parseLocalDate(value)))
  }

  return (
    <div className="schedule-page">
      <header className="header">
        <h1>Расписание</h1>
        <div className="header-actions">
          {isManager && (
            <button onClick={() => openNewShift()}>Добавить смену</button>
          )}
          {isManager && (
            <button onClick={openWishesManage}>Пожелания</button>
          )}
          <button onClick={() => setShowWishModal(true)}>Пожелание</button>
          <button onClick={openNotices}>
            Уведомления{unreadCount > 0 ? ` (${unreadCount})` : ''}
          </button>
          <button onClick={onLogout}>Выйти</button>
        </div>
      </header>

      <div className="controls">
        <button onClick={() => setWeekStart(addDays(weekStart, -7))}>
          ← Пред.
        </button>
        <span className="week-label">
          {weekFrom} — {weekTo}
        </span>
        <button onClick={() => setWeekStart(addDays(weekStart, 7))}>
          След. →
        </button>
        <button onClick={() => setWeekStart(startOfWeek(new Date()))}>
          Текущая
        </button>
        <input
          type="date"
          value={toDateStr(weekStart)}
          onChange={e => handleDatePick(e.target.value)}
          title="Выбрать дату"
        />

        <select
          value={selectedBranchId ?? ''}
          onChange={e =>
            setSelectedBranchId(e.target.value ? Number(e.target.value) : null)
          }
          title="Кофейня"
        >
          <option value="">Все кофейни</option>
          {branches.map(b => (
            <option key={b.id} value={b.id}>
              {b.name}
            </option>
          ))}
        </select>
      </div>

      <div className="tabs">
        <button
          className={tab === 'general' ? 'active' : ''}
          onClick={() => setTab('general')}
        >
          Общее
        </button>
        <button
          className={tab === 'personal' ? 'active' : ''}
          onClick={() => setTab('personal')}
        >
          Личное
        </button>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="table-wrapper">
        {loading ? (
          <div className="loading">Загрузка…</div>
        ) : visibleShifts.length === 0 ? (
          <div className="empty">На этой неделе смен нет</div>
        ) : (
          <table className="schedule-table">
            <thead>
              <tr>
                {days.map(d => (
                  <th key={toDateStr(d)}>
                    {d.toLocaleDateString('ru-RU', {
                      weekday: 'short',
                      day: 'numeric',
                      month: 'numeric',
                    })}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                {days.map(d => {
                  const dayStr = toDateStr(d)
                  const dayShifts = visibleShifts.filter(
                    s => s.date_shift === dayStr,
                  )
                  return (
                    <td key={dayStr}>
                      {dayShifts.map(s => (
                        <div
                          key={s.id}
                          className={`shift-card ${!s.is_published ? 'draft' : ''}`}
                          onClick={() => isManager && openEditShift(s)}
                          style={{ cursor: isManager ? 'pointer' : 'default' }}
                        >
                          <div className="name">
                            {userLabel(s.user)}
                          </div>
                          <div className="time">
                            {formatTime(s.dbegin)}–{formatTime(s.dend)}
                          </div>

                          {s.branch && usersById[s.user]?.branch_name && (
                            <div className="branch-name">
                              {usersById[s.user].branch_name}
                            </div>
                          )}

                          {!s.is_published && (
                            <div className="draft-label">Черновик</div>
                          )}
                          {s.is_published && s.modified_after_publish && (
                            <div className="draft-label">
                              Изменено после публикации
                            </div>
                          )}

                          {tab === 'personal' &&
                            colleagueNames[s.id]?.length > 0 && (
                              <div className="colleagues">
                                Коллеги: {colleagueNames[s.id].join(', ')}
                              </div>
                            )}

                          {isManager && (
                            <div
                              className="actions"
                              onClick={e => e.stopPropagation()}
                            >
                              <button onClick={() => openEditShift(s)}>
                                Изменить
                              </button>
                              {!s.is_published && (
                                <button onClick={() => publishShift(s)}>
                                  Опубликовать
                                </button>
                              )}
                              <button onClick={() => markAbsent(s)}>
                                Не пришёл
                              </button>
                              <button onClick={() => deleteShift(s)}>
                                Удалить
                              </button>
                            </div>
                          )}
                        </div>
                      ))}
                    </td>
                  )
                })}
              </tr>
            </tbody>
          </table>
        )}
      </div>

      {!loading && (
        <div className="totals">
          Итого: {totals.count} смен, {totals.hours} ч{' '}
          {String(totals.minutes).padStart(2, '0')} мин
        </div>
      )}

      {/* Модалка смены */}
      {showShiftModal && (
        <div className="modal-backdrop" onClick={() => setShowShiftModal(false)}>
          <form
            className="modal"
            onSubmit={saveShift}
            onClick={e => e.stopPropagation()}
          >
            <h2>{editingShift ? 'Редактировать смену' : 'Добавить смену'}</h2>

            <label>
              Сотрудник
              <select
                value={formUser}
                onChange={e => {
                  const uid = Number(e.target.value)
                  setFormUser(uid)
                  const u = usersById[uid]
                  if (u?.branch) setFormBranch(u.branch)
                }}
              >
                <option value={0}>— выберите —</option>
                {users.map(u => (
                  <option key={u.id} value={u.id}>
                    {userLabel(u.id)}
                  </option>
                ))}
              </select>
            </label>

            {branches.length > 0 && (
              <label>
                Кофейня
                <select
                  value={formBranch}
                  onChange={e => setFormBranch(Number(e.target.value))}
                >
                  <option value={0}>— не указана —</option>
                  {branches.map(b => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              </label>
            )}

            <label>
              Дата
              <input
                type="date"
                value={formDate}
                onChange={e => setFormDate(e.target.value)}
              />
            </label>

            <label>
              Начало
              <input
                type="time"
                value={formStart}
                onChange={e => setFormStart(e.target.value)}
              />
            </label>

            <label>
              Окончание
              <input
                type="time"
                value={formEnd}
                onChange={e => setFormEnd(e.target.value)}
              />
            </label>

            {wishHint.length > 0 && (
              <div className="wish-hint">
                {wishHint.map(w => (
                  <div key={w.id}>
                    Пожелание на {w.leave_date}: {w.comment || '(без комментария)'}
                    {w.check_manager ? ' — согласовано' : ''}
                  </div>
                ))}
              </div>
            )}

            {formError && <div className="error">{formError}</div>}

            <div className="modal-actions">
              <button
                type="button"
                onClick={() => setShowShiftModal(false)}
              >
                Отмена
              </button>
              <button type="submit" disabled={savingShift}>
                {savingShift ? 'Сохранение…' : 'Сохранить'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Модалка пожелания (сотрудник/управляющий) */}
      {showWishModal && (
        <div className="modal-backdrop" onClick={() => setShowWishModal(false)}>
          <form
            className="modal"
            onSubmit={submitWish}
            onClick={e => e.stopPropagation()}
          >
            <h2>Пожелание по смене</h2>

            <label>
              Дата
              <input
                type="date"
                value={wishDate}
                onChange={e => setWishDate(e.target.value)}
              />
            </label>

            <label>
              Комментарий (до 100 символов)
              <input
                type="text"
                maxLength={100}
                value={wishComment}
                onChange={e => setWishComment(e.target.value)}
              />
            </label>

            {wishError && <div className="error">{wishError}</div>}

            <div className="modal-actions">
              <button
                type="button"
                onClick={() => setShowWishModal(false)}
              >
                Отмена
              </button>
              <button type="submit" disabled={savingWish}>
                {savingWish ? 'Отправка…' : 'Отправить'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Модалка управления пожеланиями (управляющий) */}
      {showWishesManageModal && (
        <div
          className="modal-backdrop"
          onClick={() => setShowWishesManageModal(false)}
        >
          <div
            className="modal"
            onClick={e => e.stopPropagation()}
            style={{ maxWidth: 600 }}
          >
            <h2>Пожелания сотрудников</h2>

            {loadingWishes ? (
              <div className="loading">Загрузка…</div>
            ) : wishesManageError ? (
              <div className="error">{wishesManageError}</div>
            ) : allWishes.length === 0 ? (
              <div className="empty">Пожеланий пока нет</div>
            ) : (
              <div className="wishes-list">
                {allWishes.map(w => (
                  <div key={w.id} className="shift-card">
                    <div className="name">{userLabel(w.user)}</div>
                    <div className="time">
                      Дата: {w.leave_date || w.period || '—'}
                    </div>
                    <div>{w.comment || '(без комментария)'}</div>
                    <div className="actions">
                      <button onClick={() => toggleWishCheck(w)}>
                        {w.check_manager ? 'Снять согласование' : 'Согласовать'}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="modal-actions">
              <button
                type="button"
                onClick={() => setShowWishesManageModal(false)}
              >
                Закрыть
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Модалка уведомлений */}
      {showNoticesModal && (
        <div
          className="modal-backdrop"
          onClick={() => setShowNoticesModal(false)}
        >
          <div
            className="modal"
            onClick={e => e.stopPropagation()}
            style={{ maxWidth: 600 }}
          >
            <h2>Уведомления</h2>

            {noticesError ? (
              <div className="error">{noticesError}</div>
            ) : notices.length === 0 ? (
              <div className="empty">Уведомлений нет</div>
            ) : (
              <div className="notices-list">
                {notices.map(n => (
                  <div
                    key={n.id}
                    className="shift-card"
                    onClick={() => markNoticeRead(n)}
                    style={{
                      cursor: n.status ? 'default' : 'pointer',
                      opacity: n.status ? 0.7 : 1,
                    }}
                  >
                    <div className="name">
                      {n.heading} {!n.status ? '•' : ''}
                    </div>
                    <div>{n.text}</div>
                    <div className="time">
                      {new Date(n.created_at).toLocaleString('ru-RU')}
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="modal-actions">
              <button
                type="button"
                onClick={() => setShowNoticesModal(false)}
              >
                Закрыть
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}