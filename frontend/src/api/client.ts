const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api').replace(/\/+$/, '')

export const MANAGER_ROLE = 2

export const ROLE_LABELS: Record<number, string> = {
  0: 'Просмотр',
  1: 'Сотрудник',
  2: 'Управляющий',
  3: 'Бариста',
  4: 'Стажёр',
  5: 'Повар',
}

export interface Branch {
  id: number
  name: string
  address: string
  is_active: boolean
}

export interface User {
  id: number
  login?: string
  position: string
  on_vacation: boolean
  is_active: boolean
  is_staff?: boolean
  is_superuser?: boolean
  fam: string
  name: string
  otch: string
  role: number
  branch: number | null
  branch_name?: string
  phonenumber?: string
  medical_status?: string
  attestation_status?: string
  birthday?: string | null
  dbegin?: string | null
  dend?: string | null
}

export type UserInput = Pick<User,
  'fam' | 'name' | 'otch' | 'role' | 'branch' | 'position' | 'is_active' | 'on_vacation'
> & { login: string; password?: string }

export function employeePosition(user: User) {
  return user.position || ROLE_LABELS[user.role] || 'Сотрудник'
}

export function availableForShifts(user: User) {
  return user.is_active && !user.on_vacation
}

export interface Shift {
  id: number
  user: number
  branch: number | null
  date_shift: string
  dbegin: string
  dend: string
  check_user: boolean
  is_published: boolean
  published_at?: string | null
  updated_at?: string
  version: number
  has_attendance?: boolean
  modified_after_publish?: boolean
  created_at: string
  create_user?: number | null
}

export interface ShiftWish {
  id: number
  user: number
  shift?: number | null
  leave_date: string | null
  period: string | null
  comment: string
  check_manager: boolean
  created_at: string
}

export interface ShiftVisit {
  id: number
  shift: number
  user: number
  dbegin: string
  dend: string | null
  status: 'on_time' | 'late' | 'absent'
  late_minutes: number
}

export interface ShiftSwapRequest {
  id: number
  shift: number
  requested_by: number
  offered_to: number
  reason: string
  colleague_accepted: boolean
  status:
    | 'pending'
    | 'pending_colleague'
    | 'pending_manager'
    | 'approved'
    | 'rejected'
    | string
  created_at: string
}

export interface Notice {
  id: number
  heading: string
  text: string
  shift: number | null
  user: number
  create_user: number | null
  status: boolean
  created_at: string
}

export interface MedicalCheckup {
  id: number
  user: number
  date_med: string
  status: string
}

export interface Attestation {
  id: number
  user: number
  date_attest: string
  status: string
}

export interface LoginResponse {
  token: string
  role: number
  user_id: number
}

export interface AuthState {
  token: string
  role: number
  userId: number
}

export function loadAuth(): AuthState | null {
  const token = sessionStorage.getItem('schedulerToken') || sessionStorage.getItem('token')
  const role = sessionStorage.getItem('role')
  const userId = sessionStorage.getItem('user_id')
  if (!token || role === null || userId === null) return null
  return { token, role: Number(role), userId: Number(userId) }
}

export function saveAuth(resp: LoginResponse) {
  sessionStorage.setItem('schedulerToken', resp.token)
  sessionStorage.setItem('role', String(resp.role))
  sessionStorage.setItem('user_id', String(resp.user_id))
}

export function clearAuth() {
  sessionStorage.removeItem('schedulerToken')
  sessionStorage.removeItem('token')
  sessionStorage.removeItem('role')
  sessionStorage.removeItem('user_id')
}

function formatDetail(detail: any): string {
  if (!detail) return ''
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.join(' ')
  if (typeof detail === 'object') {
    const messages: string[] = []
    for (const [k, v] of Object.entries(detail)) {
      const val = Array.isArray(v) ? v.join(' ') : String(v)
      if (k === 'non_field_errors' || k === 'detail' || k === 'error') {
        messages.push(val)
      } else if (k === 'login' || k === 'password') {
        messages.push(`${k === 'login' ? 'Логин' : 'Пароль'}: ${val}`)
      } else {
        messages.push(`${k}: ${val}`)
      }
    }
    return messages.join('; ')
  }
  return String(detail)
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = loadAuth()?.token || sessionStorage.getItem('schedulerToken')
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  }
  if (token && path !== '/login/') headers['Authorization'] = `Token ${token}`

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers })
  if (!res.ok) {
    let detail: any = null
    try {
      detail = await res.json()
    } catch {
      // ignore non-json response
    }
    const msg = formatDetail(detail) || res.statusText || `HTTP ${res.status}`
    const err = new Error(msg) as any
    err.status = res.status
    err.detail = detail
    throw err
  }
  if (res.status === 204) return undefined as T
  return res.json()
}

export const api = {
  // Auth
  login: (login: string, password: string) =>
    request<LoginResponse>('/login/', {
      method: 'POST',
      body: JSON.stringify({ login, password }),
    }),

  // Branches
  listBranches: (activeOnly = true) =>
    request<Branch[]>(`/branches/${activeOnly ? '?active=1' : ''}`),

  // Users
  listUsers: (branchId?: number) =>
    request<User[]>(`/users/${branchId ? `?branch=${branchId}` : ''}`),

  createUser: (data: UserInput) =>
    request<User>('/users/', { method: 'POST', body: JSON.stringify(data) }),

  updateUser: (id: number, data: Partial<UserInput>) =>
    request<User>(`/users/${id}/`, { method: 'PATCH', body: JSON.stringify(data) }),

  me: () => request<User & { unread_notices: number }>('/users/me/'),

  // Shifts
  listShifts: (fromDate: string, toDate: string, branchId?: number) => {
    const q = new URLSearchParams({ from_date: fromDate, to_date: toDate })
    if (branchId) q.set('branch', String(branchId))
    return request<Shift[]>(`/shifts/?${q.toString()}`)
  },

  createShift: (data: Partial<Shift>) =>
    request<Shift>('/shifts/', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  updateShift: (id: number, data: Partial<Shift>) =>
    request<Shift>(`/shifts/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),

  deleteShift: (id: number) =>
    request<void>(`/shifts/${id}/`, { method: 'DELETE' }),

  acceptShift: (id: number, version: number) =>
    request<{ message: string }>(`/shifts/${id}/accept/`, {
      method: 'POST',
      body: JSON.stringify({ version }),
    }),

  markAbsent: (shiftId: number) =>
    request<ShiftVisit>(`/shifts/${shiftId}/mark_absent/`, { method: 'POST' }),

  publishAllShifts: () =>
    request<{ message: string }>('/shifts/publish_all/', { method: 'POST' }),

  // Wishes
  listWishes: (
    params: {
      userId?: number
      leaveDate?: string
      branchId?: number
      period?: string
    } = {},
  ) => {
    const q = new URLSearchParams()
    if (params.userId) q.set('user', String(params.userId))
    if (params.leaveDate) q.set('leave_date', params.leaveDate)
    if (params.branchId) q.set('branch', String(params.branchId))
    if (params.period) q.set('period', params.period)
    const qs = q.toString()
    return request<ShiftWish[]>(`/shift-wishes/${qs ? '?' + qs : ''}`)
  },

  createWish: (data: { leave_date: string; comment: string }) =>
    request<ShiftWish>('/shift-wishes/', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  toggleWishCheck: (id: number) =>
    request<ShiftWish>(`/shift-wishes/${id}/toggle_check/`, {
      method: 'POST',
    }),

  // Shift visits
  listVisits: () => request<ShiftVisit[]>('/shift-visits/'),

  checkIn: (shift: number) =>
    request<{
      message: string
      visit_id: number
      status: ShiftVisit['status']
      late_minutes: number
    }>('/shift-visits/check_in/', { method: 'POST', body: JSON.stringify({ shift }) }),

  checkOut: (visitId: number) =>
    request<{ message: string; worked_hours: number | null }>(
      `/shift-visits/${visitId}/check_out/`,
      { method: 'POST' },
    ),

  // Swap requests
  listSwapRequests: () =>
    request<ShiftSwapRequest[]>('/shift-swap-requests/'),

  createSwapRequest: (data: {
    shift: number
    offered_to: number
    reason?: string
  }) =>
    request<ShiftSwapRequest>('/shift-swap-requests/', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  acceptSwap: (id: number) =>
    request<ShiftSwapRequest>(`/shift-swap-requests/${id}/accept/`, {
      method: 'POST',
    }),

  rejectSwap: (id: number) =>
    request<ShiftSwapRequest>(`/shift-swap-requests/${id}/reject/`, {
      method: 'POST',
    }),

  approveSwap: (id: number) =>
    request<{ message: string }>(`/shift-swap-requests/${id}/approve/`, {
      method: 'POST',
    }),

  // Notices
  listNotices: () => request<Notice[]>('/notices/'),

  markNoticeRead: (id: number) =>
    request<Notice>(`/notices/${id}/mark_read/`, { method: 'POST' }),

  markAllNoticesRead: () =>
    request<{ updated: number }>('/notices/mark_all_read/', {
      method: 'POST',
    }),

  unreadNotices: () => request<{ unread: number }>('/notices/unread_count/'),

  // Medical & attestations
  listMedical: (userId?: number) =>
    request<MedicalCheckup[]>(
      `/medical-checkups/${userId ? `?user=${userId}` : ''}`,
    ),

  listAttestations: (userId?: number) =>
    request<Attestation[]>(
      `/attestations/${userId ? `?user=${userId}` : ''}`,
    ),

  // Stats
  hoursStats: (
    params: {
      fromDate?: string
      toDate?: string
      branchId?: number
      userId?: number
      exportCsv?: boolean
    } = {},
  ) => {
    const q = new URLSearchParams()
    if (params.fromDate) q.set('from_date', params.fromDate)
    if (params.toDate) q.set('to_date', params.toDate)
    if (params.branchId) q.set('branch', String(params.branchId))
    if (params.userId) q.set('user', String(params.userId))
    if (params.exportCsv) q.set('export', 'csv')
    return request<any>(`/stats/hours/?${q.toString()}`)
  },
}

export async function downloadHoursCsv(
  params: {
    fromDate?: string
    toDate?: string
    branchId?: number
    userId?: number
  } = {},
) {
  const auth = loadAuth()
  const q = new URLSearchParams()
  if (params.fromDate) q.set('from_date', params.fromDate)
  if (params.toDate) q.set('to_date', params.toDate)
  if (params.branchId) q.set('branch', String(params.branchId))
  if (params.userId) q.set('user', String(params.userId))
  q.set('export', 'csv')

  const res = await fetch(`${API_BASE}/stats/hours/?${q.toString()}`, {
    headers: auth ? { Authorization: `Token ${auth.token}` } : {},
  })
  if (!res.ok) {
    throw new Error('Не удалось скачать CSV')
  }

  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'hours_stats.csv'
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
