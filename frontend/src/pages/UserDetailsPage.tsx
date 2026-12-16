import { useState, type FormEvent } from "react";
import { api, ROLE_LABELS, type Branch, type User, type UserInput } from "../api/client";
import "./UserDetailsPage.css";

const positions = ["Бариста", "Старший бариста", "Повар", "Управляющий", "Стажёр", "Сотрудник"];

type Props = {
    employee: User | null;
    branches: Branch[];
    canEdit: boolean;
    isSelf: boolean;
    onBack: () => void;
    onSave: (employee: User) => void;
    onLogout: () => void;
};

export default function UserDetailsPage({ employee, branches, canEdit, isSelf, onBack, onSave, onLogout }: Props) {
    const [lastName, setLastName] = useState(employee?.fam ?? "");
    const [firstName, setFirstName] = useState(employee?.name ?? "");
    const [middleName, setMiddleName] = useState(employee?.otch ?? "");
    const [position, setPosition] = useState(employee?.position ?? "");
    const [role, setRole] = useState(employee?.role ?? 1);
    const [branch, setBranch] = useState(employee?.branch ?? null);
    const [status, setStatus] = useState(
        employee && !employee.is_active ? "inactive" : employee?.on_vacation ? "vacation" : "active"
    );
    const [login, setLogin] = useState(employee?.login ?? "");
    const [password, setPassword] = useState("");
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState("");

    async function handleSave(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!canEdit || saving) return;
        setSaving(true);
        setError("");
        const data: UserInput = {
            fam: lastName.trim(), name: firstName.trim(), otch: middleName.trim(),
            login: login.trim(), role, position, branch,
            is_active: status !== "inactive", on_vacation: status === "vacation",
            ...(password ? { password } : {}),
        };
        try {
            const changes = employee && Object.fromEntries(
                Object.entries(data).filter(([key, value]) =>
                    key === "password" || value !== employee[key as keyof User]
                )
            );
            const saved = employee && changes
                ? await api.updateUser(employee.id, changes)
                : await api.createUser(data);
            if (isSelf && password) onLogout();
            else onSave(saved);
        } catch (err) {
            setError(err instanceof Error && !(err instanceof TypeError)
                ? err.message : "Не удалось сохранить данные. Проверьте соединение и повторите попытку.");
            setSaving(false);
        }
    }

    return (
        <div className="user-details-page">
            <header className="user-details-header">
                <h1>{employee ? "Данные пользователя" : "Новый пользователь"}</h1>
                <button type="button" onClick={onBack} disabled={saving}>← Список пользователей</button>
            </header>

            <form className="user-details-card" onSubmit={handleSave}>
                <div className="user-details-person">
                    <div className="user-details-avatar">
                        {lastName.charAt(0)}{firstName.charAt(0)}
                    </div>
                    <div>
                        <h2>{[lastName, firstName, middleName].filter(Boolean).join(" ") || "Новый сотрудник"}</h2>
                        <p>{position || ROLE_LABELS[role]}</p>
                    </div>
                </div>

                <fieldset disabled={!canEdit || saving}>
                    <div className="user-details-fields">
                        <label>
                            Фамилия
                            <input value={lastName} onChange={e => setLastName(e.target.value)} required maxLength={50} />
                        </label>
                        <label>
                            Имя
                            <input value={firstName} onChange={e => setFirstName(e.target.value)} required maxLength={50} />
                        </label>
                        <label>
                            Отчество
                            <input value={middleName} onChange={e => setMiddleName(e.target.value)} maxLength={50} />
                        </label>
                        <label>
                            Должность
                            <select value={position} onChange={e => setPosition(e.target.value)}>
                                <option value="">По роли ({ROLE_LABELS[role]})</option>
                                {positions.map(title => <option key={title}>{title}</option>)}
                            </select>
                        </label>
                        <label>
                            Роль
                            <select value={role} disabled={isSelf} onChange={e => setRole(Number(e.target.value))}>
                                {Object.entries(ROLE_LABELS).map(([value, label]) =>
                                    <option key={value} value={value}>{label}</option>
                                )}
                            </select>
                        </label>
                    </div>

                    <div className="user-details-credentials">
                        <label>
                            Кофейня
                            {canEdit ? (
                                <select value={branch ?? ""} onChange={e => setBranch(Number(e.target.value) || null)}>
                                    <option value="">Не назначена</option>
                                    {branches.filter(b => b.is_active || b.id === employee?.branch).map(b =>
                                        <option key={b.id} value={b.id}>{b.name}</option>
                                    )}
                                </select>
                            ) : <input readOnly value={employee?.branch_name || "Не назначена"} />}
                        </label>
                        <label>
                            Статус
                            <select value={status} onChange={e => setStatus(e.target.value)}>
                                <option value="active">Активен</option>
                                <option value="vacation">В отпуске</option>
                                {!isSelf && <option value="inactive">Неактивен</option>}
                            </select>
                        </label>
                    </div>

                    {canEdit && (
                        <div className="user-details-credentials">
                            <label>
                                Логин
                                <input value={login} onChange={e => setLogin(e.target.value)}
                                       required maxLength={50} autoComplete="off" />
                            </label>
                            <label>
                                {employee ? "Новый пароль" : "Пароль"}
                                <input type="password" value={password} autoComplete="new-password"
                                       onChange={e => setPassword(e.target.value)}
                                       placeholder={employee ? "Оставьте пустым" : "Не менее 8 символов"}
                                       required={!employee} minLength={8} maxLength={128} />
                            </label>
                        </div>
                    )}
                </fieldset>
                {isSelf && password && <p>После смены пароля войдите заново.</p>}
                {error && <p className="error" role="alert">{error}</p>}
                <div className="user-details-buttons">
                    <button type="button" onClick={onBack} disabled={saving}>{canEdit ? "Отмена" : "Назад"}</button>
                    {canEdit && <button type="submit" disabled={saving}>{saving ? "Сохранение…" : "Сохранить"}</button>}
                </div>
            </form>
        </div>
    );
}
