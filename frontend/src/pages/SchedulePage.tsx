import MonthCalendar from '../components/MonthCalendar'
import type { Page } from '../components/Sidebar'
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore, FormEvent } from 'react'
import {
  api,
  Branch,
  Notice,
  Shift,
  ShiftWish,
  User,
  AuthState,
  MANAGER_ROLE,
  availableForShifts,
  employeePosition,
} from '../api/client'

interface Props {
  auth: AuthState
  onNavigate: (page: Page) => void
}

const mobileScreen = window.matchMedia('(max-width: 768px)')
const weekdays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']

function subscribeScreen(onChange: () => void) {
  mobileScreen.addEventListener('change', onChange)
  return () => mobileScreen.removeEventListener('change', onChange)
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

function todayInMoscow() {
  return parseLocalDate(new Date().toLocaleDateString('sv-SE', { timeZone: TZ }))
}

const filters = [
  ['general', 'Общее'], ['personal', 'Личное'], ['barista', 'Бариста'], ['cook', 'Поваров'],
] as const

export default function SchedulePage({ auth, onNavigate }: Props) {
  const [selectedDate, setSelectedDate] = useState(todayInMoscow)
  const mobile = useSyncExternalStore(subscribeScreen, () => mobileScreen.matches)
  const selectedDay = toDateStr(selectedDate)
  const weekStart = useMemo(() => startOfWeek(selectedDate), [selectedDate])
  const [search, setSearch] = useState('')
  const [swapCount, setSwapCount] = useState(0)
  const [branches, setBranches] = useState<Branch[]>([])
  const [selectedBranchId, setSelectedBranchId] = useState<number | null>(null)

  const [shifts, setShifts] = useState<Shift[]>([])
  const [users, setUsers] = useState<User[]>([])
  const [tab, setTab] = useState<typeof filters[number][0]>('general')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [loadError, setLoadError] = useState('')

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
  const [wishDate, setWishDate] = useState<string>(() => toDateStr(todayInMoscow()))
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

  const year = selectedDate.getFullYear()
  const month = selectedDate.getMonth()
  const rangeFrom = toDateStr(startOfWeek(new Date(year, month, 1)))
  const rangeTo = toDateStr(addDays(startOfWeek(new Date(year, month + 1, 0)), 6))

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
    return `${userName(id)} (${employeePosition(u)})`
  }

  const refreshUnread = useCallback(async () => {
    try {
      const res = await api.unreadNotices()
      setUnreadCount(res.unread)
    } catch {
      // тихо игнорируем, чтобы не ломать экран
    }
  }, [])

  const loadBranches = async () => {
    try {
      const list = await api.listBranches(true)
      setBranches(list)
    } catch {
      setBranches([])
    }
  }

  // A slow response for a previous week must not replace the selected week.
  const latestLoad = useRef(0)
  const loadData = useCallback(async (background = false) => {
    const request = ++latestLoad.current
    if (!background) {
      setLoading(true)
      setError('')
      setLoadError('')
    }
    try {
      const [sh, us] = await Promise.all([
        api.listShifts(rangeFrom, rangeTo, selectedBranchId ?? undefined),
        api.listUsers(),
      ])
      if (request !== latestLoad.current) return
      setShifts(sh)
      setUsers(us)
      setLoadError('')
    } catch (err: any) {
      if (request !== latestLoad.current) return
      if (!background) setShifts([])
      setLoadError(errorText(err) || 'Не удалось обновить расписание')
    } finally {
      if (request === latestLoad.current) setLoading(false)
    }
  }, [rangeFrom, rangeTo, selectedBranchId])

  useEffect(() => {
    api.listSwapRequests().then(list => setSwapCount(
      list.filter(r => r.status.startsWith('pending')).length
    )).catch(() => {})
    loadBranches()
    refreshUnread()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    loadData()
    const refresh = () => {
      if (document.hidden) return
      loadData(true)
      refreshUnread()
    }
    const timer = window.setInterval(refresh, 30_000)
    window.addEventListener('focus', refresh)
    document.addEventListener('visibilitychange', refresh)
    return () => {
      latestLoad.current++
      window.clearInterval(timer)
      window.removeEventListener('focus', refresh)
      document.removeEventListener('visibilitychange', refresh)
    }
  }, [loadData, refreshUnread])

  const days = useMemo(
    () => Array.from({ length: 7 }, (_, i) => addDays(weekStart, i)),
    [weekStart],
  )

  const matchesEmployee = (id: number) => {
    if (tab === 'personal' && id !== auth.userId) return false
    const employee = usersById[id]
    const position = employee && employeePosition(employee)
    if (tab === 'barista' && !['Бариста', 'Старший бариста'].includes(position)) return false
    if (tab === 'cook' && position !== 'Повар') return false
    return userName(id).toLowerCase().includes(search.trim().toLowerCase())
  }

  const filteredShifts = shifts.filter(s => matchesEmployee(s.user))
  const visibleShifts = filteredShifts.filter(s => s.date_shift >= weekFrom && s.date_shift <= weekTo)
  const wishes = allWishes.filter(w => w.leave_date && matchesEmployee(w.user))
  const weekWishes = wishes.filter(w => w.leave_date && w.leave_date >= weekFrom && w.leave_date <= weekTo)

  const colleagueNames = useMemo(() => {
    const res: Record<number, string[]> = {}
    if (tab !== 'personal') return res
    const publishedOthers = shifts.filter(
      s => s.is_published && s.user !== auth.userId,
    )
    for (const s of visibleShifts) {
      const names = new Set<string>()
      for (const o of publishedOthers) {
        if (s.branch === o.branch && overlaps(s, o)) names.add(userName(o.user))
      }
      res[s.id] = Array.from(names)
    }
    return res
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [visibleShifts, shifts, auth.userId, usersById, tab])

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

  const availableEmployees = users.filter(availableForShifts)
  const currentShift = editingShift && shifts.find(s => s.id === editingShift.id)
  const changedWhileEditing = editingShift && currentShift?.version !== editingShift.version
  const readOnly = changedWhileEditing || currentShift?.has_attendance

  const openNewShift = (date?: string, employeeId?: number) => {
    const firstEmployee = employeeId ? usersById[employeeId] : availableEmployees.find(u => u.role !== MANAGER_ROLE) || availableEmployees[0]
    setEditingShift(null)
    setFormUser(employeeId || firstEmployee?.id || 0)
    setFormBranch(selectedBranchId || firstEmployee?.branch || 0)
    setFormDate(date || toDateStr(selectedDate))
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
    if (readOnly) return
    setFormError('')
    if (!availableEmployees.some(user => user.id === formUser)) {
      setFormError('Выберите активного сотрудника, который не находится в отпуске.')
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
      if (mobile && formDate !== selectedDay) {
        setSelectedDate(parseLocalDate(formDate))
        if (formDate < weekFrom || formDate > weekTo) return
      }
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
      setShowShiftModal(false)
      await loadData()
      refreshUnread()
    } catch (err: any) {
      setFormError(errorText(err))
    }
  }

  const deleteShift = async (shift: Shift) => {
    if (!window.confirm('Удалить смену?')) return
    try {
      await api.deleteShift(shift.id)
      setShowShiftModal(false)
      await loadData()
      refreshUnread()
    } catch (err: any) {
      setFormError(errorText(err))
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
      const created = await api.createWish({ leave_date: wishDate, comment: wishComment })
      setAllWishes(prev => [created, ...prev.filter(w => w.id !== created.id)])
      setShowWishModal(false)
      setWishComment('')
    } catch (err: any) {
      setWishError(errorText(err))
    } finally {
      setSavingWish(false)
    }
  }

  useEffect(() => {
    let active = true
    if (!showWishesManageModal) setAllWishes([])
    setWishesManageError('')
    setLoadingWishes(true)
    api.listWishes({ branchId: selectedBranchId ?? undefined })
      .then(list => { if (active) setAllWishes(list) })
      .catch(err => {
        if (active) setWishesManageError(errorText(err) || 'Не удалось загрузить пожелания')
      })
      .finally(() => { if (active) setLoadingWishes(false) })
    return () => { active = false }
  }, [selectedBranchId, rangeFrom, showWishesManageModal])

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
    loadData(true)
    refreshUnread()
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

  const calendar = (
    <MonthCalendar selectedDate={selectedDate} onDateSelect={setSelectedDate}
      shiftDates={new Set(filteredShifts.map(s => s.date_shift))}
      wishDates={new Set(wishes.map(w => w.leave_date!))}
    />
  )
  const dayCards = new Map<number, { wishes: ShiftWish[], shifts: Shift[] }>()
  function cardFor(id: number) {
    const card = dayCards.get(id) ?? { wishes: [], shifts: [] }
    dayCards.set(id, card)
    return card
  }
  if (mobile) {
    for (const wish of weekWishes) {
      if (wish.leave_date === selectedDay) cardFor(wish.user).wishes.push(wish)
    }
    for (const shift of visibleShifts) {
      if (shift.date_shift === selectedDay) cardFor(shift.user).shifts.push(shift)
    }
  }
  const employeeIds = [...new Set([...visibleShifts.map(s => s.user), ...weekWishes.map(w => w.user)])]
  const weekTitle = [days[0], days[6]].map(d =>
    d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })
  ).join(' — ')

  async function acceptShift(shift: Shift) {
    try {
      await api.acceptShift(shift.id, shift.version)
      await loadData()
    } catch (err) {
      await loadData(true)
      setError(errorText(err))
    }
  }

  function wishCard(w: ShiftWish) {
    return (
      <div key={w.id} className="day-wish">
        <strong>{w.check_manager ? '✓ Согласовано' : 'Пожелание'}</strong>
        {w.comment && <div>{w.comment}</div>}
      </div>
    )
  }

  function shiftCell(s: Shift) {
    const branch = branches.find(b => b.id === s.branch)
    return (
      <div className={'shift-cell shift-work' + (s.is_published ? '' : ' draft')} key={s.id}>
        {isManager ? (
          <button className="shift-time" title={s.has_attendance ? 'Просмотр' : 'Изменить'} onClick={() => openEditShift(s)}>
            {formatTime(s.dbegin)} – {formatTime(s.dend)}
            {mobile && (s.has_attendance ? ' · Просмотр' : ' · Изменить')}
          </button>
        ) : <span>{formatTime(s.dbegin)} – {formatTime(s.dend)}</span>}
        {(branch || mobile) && <small>{branch?.name || 'Кофейня не указана'}</small>}
        {mobile && s.is_published && <small>{s.check_user ? 'Смена принята' : 'Опубликовано'}</small>}
        {!s.is_published && <small>Черновик</small>}
        {s.modified_after_publish && <small>Изменено после публикации</small>}
        {tab === 'personal' && colleagueNames[s.id]?.length > 0 &&
          <small className="colleagues">Коллеги: {colleagueNames[s.id].join(', ')}</small>}
        {!mobile && s.is_published && s.user === auth.userId && s.check_user && <small>Принято</small>}
        {s.is_published && s.user === auth.userId && !s.check_user &&
          <button onClick={() => acceptShift(s)}>Принять</button>}
        {isManager && !s.is_published &&
          <button onClick={() => publishShift(s)}>Опубликовать</button>}
      </div>
    )
  }

  return (
    <div className="schedule-content">
      <header className="schedule-header">
        <h1>Расписание</h1>
        <div className="schedule-tools">
          {isManager && <button onClick={() => openNewShift()}>Добавить смену</button>}
          {isManager && <button onClick={() => setShowWishesManageModal(true)}>Все пожелания</button>}
          <button onClick={() => { setWishError(''); setWishDate(toDateStr(selectedDate)); setShowWishModal(true) }}>Добавить пожелание</button>
        </div>
        <div className="header-actions">
          <button aria-label="Уведомления" onClick={openNotices}>
            ♧{unreadCount > 0 && <sup>{unreadCount}</sup>}
          </button>
          <button aria-label="Профиль" onClick={() => onNavigate('profile')}>
            <img src="./profile.svg" alt="" className="profile-icon" />
          </button>
        </div>
      </header>
      <main className="schedule-main">
        <section className="schedule-left">
          {!mobile && <div className="placeholder-card">{calendar}</div>}
          <div className="placeholder-card schedule-filters">
            <h3>Расписание</h3>
            {filters.map(([value, label]) =>
              <label key={value}>
                <input type="radio" name="schedule-filter" value={value} checked={tab === value}
                       onChange={() => setTab(value)} />
                {label}
              </label>
            )}
            {branches.length > 0 && (
              <select aria-label="Кофейня" value={selectedBranchId ?? ''}
                      onChange={e => setSelectedBranchId(Number(e.target.value) || null)}>
                <option value="">Все кофейни</option>
                {branches.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}
              </select>
            )}
          </div>
          {mobile && (
            <details className="placeholder-card mobile-calendar">
              <summary>Календарь на месяц</summary>
              {calendar}
            </details>
          )}
          <div className="placeholder-card statistics-card">
            <div className="statistics-line">Смен на неделе : <strong>{loading || loadError ? '—' : totals.count}</strong></div>
            <div className="statistics-line">Плановые часы:
              <strong>{loading || loadError ? '—' : `${totals.hours} ч ${pad(totals.minutes)} мин`}</strong>
            </div>
            <button className="statistics-line" onClick={() => onNavigate('swaps')}>
              Запрос на обмен: <strong className="statistics-requests">{swapCount}</strong>
            </button>
          </div>
        </section>
        <section className="schedule-right">
          <div className="schedule-toolbar">
            <span>{weekTitle}</span>
            <input type="search" placeholder="Поиск" value={search} onChange={e => setSearch(e.target.value)} />
          </div>
          <div className="schedule-table">
            <div className="week-controls">
              <button onClick={() => setSelectedDate(addDays(selectedDate, -7))}>← Пред.</button>
              <button onClick={() => setSelectedDate(todayInMoscow())}>Текущая</button>
              <button onClick={() => setSelectedDate(addDays(selectedDate, 7))}>След. →</button>
            </div>
            {mobile && (
              <div className="day-picker" role="group" aria-label="День недели">
                {days.map((day, index) => (
                  <button key={toDateStr(day)} aria-pressed={toDateStr(day) === selectedDay}
                          aria-label={day.toLocaleDateString('ru-RU', { weekday: 'long', day: 'numeric', month: 'long' })}
                          onClick={() => setSelectedDate(day)}>
                    {weekdays[index]}<strong>{pad(day.getDate())}</strong>
                  </button>
                ))}
              </div>
            )}
            {wishesManageError && <div className="error" role="alert">{wishesManageError}</div>}
            {(error || loadError) && <div className="error" role="alert">{error || loadError}</div>}
            {loading ? <div className="schedule-empty">Загрузка…</div> :
              mobile ? (
                <div className="day-schedule" aria-live="polite">
                  {!dayCards.size && !loadError && <p>На этот день смен нет</p>}
                  {Array.from(dayCards, ([id, card]) => (
                    <article key={id}>
                      <strong>{userName(id)}</strong>
                      <div>{usersById[id] && employeePosition(usersById[id])}</div>
                      {card.wishes.map(wishCard)}
                      {card.shifts.map(shiftCell)}
                    </article>
                  ))}
                </div>
              ) :
              <div className="schedule-grid">
                <div className="schedule-grid-empty" />
                {days.map((d, index) =>
                  <div className="schedule-day-header" key={index}>
                    <strong>{pad(d.getDate())}</strong>
                    <span>{weekdays[index]}</span>
                  </div>
                )}
                {employeeIds.length === 0 && !error && !loadError &&
                  <div className="schedule-empty">На этой неделе смен нет</div>}
                {employeeIds.map(id => (
                  <div className="schedule-row" key={id}>
                    <div className="employee-info">
                      <span>{userName(id)}</span>
                      <small>{usersById[id] && employeePosition(usersById[id])}</small>
                    </div>
                    {days.map(d => {
                      const date = toDateStr(d)
                      const shifts = visibleShifts.filter(s => s.user === id && s.date_shift === date)
                      const notes = weekWishes.filter(w => w.user === id && w.leave_date === date)
                      return (
                        <div className="shift-stack" key={date}>
                          {shifts.map(shiftCell)}
                          {notes.map(wishCard)}
                          {!shifts.length && (isManager && usersById[id] && availableForShifts(usersById[id]) ? (
                            <button className="shift-cell shift-off" onClick={() => openNewShift(date, id)}
                              aria-label={`Добавить смену — ${userName(id)}, ${date}`}>+ Смена</button>
                          ) : !notes.length && <div className="shift-cell shift-off">Выходной</div>)}
                        </div>
                      )
                    })}
                  </div>
                ))}
              </div>
            }
          </div>
        </section>
      </main>

      {/* Модалка смены */}
      {showShiftModal && (
        <div className="feature-overlay" onClick={() => setShowShiftModal(false)}>
          <form
            className="feature-form"
            onSubmit={saveShift}
            onClick={e => e.stopPropagation()}
          >
            <h2>{readOnly ? 'Смена' : editingShift ? 'Редактировать смену' : 'Добавить смену'}</h2>
            {changedWhileEditing
              ? <div className="error" role="alert">Расписание изменилось. Закройте форму и откройте смену заново.</div>
              : currentShift?.has_attendance &&
                <div>По смене уже есть отметка. Изменение и удаление недоступны.</div>}

            <label>
              Сотрудник
              <select
                value={formUser}
                disabled={readOnly}
                onChange={e => {
                  const uid = Number(e.target.value)
                  setFormUser(uid)
                  const u = usersById[uid]
                  if (!selectedBranchId && u?.branch) setFormBranch(u.branch)
                }}
              >
                <option value={0}>— выберите —</option>
                {usersById[formUser] && !availableForShifts(usersById[formUser]) &&
                  <option value={formUser} disabled>{userLabel(formUser)} — недоступен</option>}
                {availableEmployees.map(u => (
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
                  disabled={readOnly}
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
                disabled={readOnly}
                onChange={e => setFormDate(e.target.value)}
              />
            </label>

            <label>
              Начало
              <input
                type="time"
                value={formStart}
                disabled={readOnly}
                onChange={e => setFormStart(e.target.value)}
              />
            </label>

            <label>
              Окончание
              <input
                type="time"
                value={formEnd}
                disabled={readOnly}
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

            {editingShift && !readOnly && (
              <div className="modal-actions">
                {editingShift.is_published && new Date(editingShift.dbegin).getTime() <= Date.now() &&
                  <button type="button" onClick={() => markAbsent(editingShift)}>Не пришёл</button>}
                <button type="button" onClick={() => deleteShift(editingShift)}>Удалить</button>
              </div>
            )}
            {formError && <div className="error">{formError}</div>}

            <div className="modal-actions">
              <button
                type="button"
                onClick={() => setShowShiftModal(false)}
              >
                {readOnly ? 'Закрыть' : 'Отмена'}
              </button>
              {!readOnly && <button type="submit" disabled={savingShift}>
                {savingShift ? 'Сохранение…' : 'Сохранить'}
              </button>}
            </div>
          </form>
        </div>
      )}

      {/* Модалка пожелания (сотрудник/управляющий) */}
      {showWishModal && (
        <div className="feature-overlay" onClick={() => setShowWishModal(false)}>
          <form
            className="feature-form"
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
          className="feature-overlay"
          onClick={() => setShowWishesManageModal(false)}
        >
          <div
            className="feature-form"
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
          className="feature-overlay"
          onClick={() => setShowNoticesModal(false)}
        >
          <div
            className="feature-form"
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
