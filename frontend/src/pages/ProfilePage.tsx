import { useEffect, useState } from 'react'
import {
  api,
  Attestation,
  AuthState,
  MedicalCheckup,
  ROLE_LABELS,
} from '../api/client'

interface Props {
  auth: AuthState
}

export default function ProfilePage({ auth }: Props) {
  const [me, setMe] = useState<any>(null)
  const [medical, setMedical] = useState<MedicalCheckup[]>([])
  const [attestations, setAttestations] = useState<Attestation[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError('')

    Promise.all([
      api.me(),
      api.listMedical(auth.userId),
      api.listAttestations(auth.userId),
    ])
      .then(([m, med, att]) => {
        if (cancelled) return
        setMe(m)
        setMedical(med)
        setAttestations(att)
      })
      .catch((e: any) => {
        if (!cancelled) setError(e.message || 'Ошибка загрузки профиля')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [auth.userId])

  if (loading) {
    return (
      <div className="schedule-page">
        <div className="loading">Загрузка…</div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="schedule-page">
        <div className="error">{error}</div>
      </div>
    )
  }

  if (!me) return null

  return (
    <div className="schedule-page">
      <header className="header">
        <h1>Профиль сотрудника</h1>
      </header>

      <div className="shift-card">
        <div className="name">
          {me.fam} {me.name} {me.otch}
        </div>
        <div>Логин: {me.login}</div>
        <div>Роль: {ROLE_LABELS[me.role] || me.role}</div>
        <div>Кофейня: {me.branch_name || 'не назначена'}</div>
        <div>Телефон: {me.phonenumber || '—'}</div>
        <div>Медосмотр: {me.medical_status}</div>
        <div>Аттестация: {me.attestation_status}</div>
        <div>Непрочитанных уведомлений: {me.unread_notices}</div>
      </div>

      <h2>Медосмотры</h2>
      {medical.length === 0 ? (
        <div className="empty">Нет записей</div>
      ) : (
        <div className="table-wrapper">
          <table className="schedule-table">
            <thead>
              <tr>
                <th>Дата</th>
                <th>Статус</th>
              </tr>
            </thead>
            <tbody>
              {medical.map(m => (
                <tr key={m.id}>
                  <td>{m.date_med}</td>
                  <td>{m.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <h2>Аттестации</h2>
      {attestations.length === 0 ? (
        <div className="empty">Нет записей</div>
      ) : (
        <div className="table-wrapper">
          <table className="schedule-table">
            <thead>
              <tr>
                <th>Дата</th>
                <th>Статус</th>
              </tr>
            </thead>
            <tbody>
              {attestations.map(a => (
                <tr key={a.id}>
                  <td>{a.date_attest}</td>
                  <td>{a.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}