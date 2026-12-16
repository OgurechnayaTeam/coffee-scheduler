import { useEffect, useState } from "react";
import { api, employeePosition, MANAGER_ROLE, type AuthState, type Branch, type User } from "../api/client";
import "./UsersPage.css";
import UserDetailsPage from "./UserDetailsPage";

type Props = {
    auth: AuthState;
    onLogout: () => void;
};

function fullName(user: User) {
    return [user.fam, user.name, user.otch].filter(Boolean).join(" ");
}

export default function UsersPage({ auth, onLogout }: Props) {
    const isManager = auth.role === MANAGER_ROLE;
    const [users, setUsers] = useState<User[]>([]);
    const [branches, setBranches] = useState<Branch[]>([]);
    const [selected, setSelected] = useState<User | "new" | null>(null);
    const [search, setSearch] = useState("");
    const [onlyActive, setOnlyActive] = useState(false);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(false);
    const [attempt, setAttempt] = useState(0);

    useEffect(() => {
        let cancelled = false;
        setLoading(true);
        setError(false);
        Promise.all([api.listUsers(), isManager ? api.listBranches(false) : []])
            .then(([people, cafes]) => {
                if (cancelled) return;
                setUsers(people);
                setBranches(cafes);
            })
            .catch(() => { if (!cancelled) setError(true); })
            .finally(() => { if (!cancelled) setLoading(false); });
        return () => { cancelled = true; };
    }, [isManager, attempt]);

    const query = search.trim().toLowerCase();
    const filteredEmployees = users.filter(user =>
        fullName(user).toLowerCase().includes(query) &&
        (!onlyActive || (user.is_active && !user.on_vacation))
    );

    function handleSave(saved: User) {
        if (selected === "new") {
            setUsers(current => [saved, ...current]);
            setSearch("");
            setOnlyActive(false);
        } else {
            setUsers(current => current.map(user => user.id === saved.id ? saved : user));
        }
        setSelected(null);
    }

    if (selected) {
        const employee = selected === "new" ? null : selected;
        return (
            <UserDetailsPage
                employee={employee}
                branches={branches}
                canEdit={isManager && !employee?.is_staff && !employee?.is_superuser}
                isSelf={employee?.id === auth.userId}
                onBack={() => setSelected(null)}
                onSave={handleSave}
                onLogout={onLogout}
            />
        );
    }

    return (
        <div className="users-page">
            <header className="users-header">
                <h1>Пользователи</h1>
            </header>

            <div className="users-toolbar">
                <input
                    type="search"
                    placeholder="Поиск"
                    aria-label="Поиск сотрудников"
                    value={search}
                    onChange={event => setSearch(event.target.value)}
                />

                <label className="users-active-filter">
                    Только активные
                    <input
                        type="checkbox"
                        checked={onlyActive}
                        onChange={event => setOnlyActive(event.target.checked)}
                    />
                </label>

                {isManager && (
                    <button className="users-add-button" disabled={loading || error} onClick={() => setSelected("new")}>
                        + Добавить
                    </button>
                )}
            </div>

            <div className="users-table" aria-busy={loading}>
                <div className="users-table-heading">
                    <span>Сотрудники</span>
                    <span>Статус</span>
                    <span>Действия</span>
                </div>

                {loading && <p className="users-empty" role="status">Загрузка…</p>}
                {error && (
                    <div className="users-empty" role="alert">
                        Не удалось загрузить сотрудников.{" "}
                        <button className="users-add-button" onClick={() => setAttempt(n => n + 1)}>Повторить</button>
                    </div>
                )}
                {filteredEmployees.map(employee => {
                    const name = fullName(employee);
                    const status = !employee.is_active ? "Неактивен" : employee.on_vacation ? "В отпуске" : "Активен";
                    return (
                        <div className="users-row" key={employee.id}>
                            <div className="users-employee">
                                <div className="users-avatar">
                                    {employee.fam.charAt(0)}{employee.name.charAt(0)}
                                </div>
                                <div className="users-employee-info">
                                    <button className="users-name-button" onClick={() => setSelected(employee)}>
                                        {name}
                                    </button>
                                    <span>{employeePosition(employee)}</span>
                                </div>
                            </div>

                            <div>
                                <span className={"users-status " + (status === "Активен"
                                    ? "users-status-active" : "users-status-vacation")}>
                                    {status}
                                </span>
                            </div>
                            <button
                                className="users-action-button"
                                aria-label={`Действия: ${name}`}
                                onClick={() => setSelected(employee)}
                            >
                                ⋮
                            </button>
                        </div>
                    );
                })}
                {!loading && !error && filteredEmployees.length === 0 && (
                    <p className="users-empty">Сотрудники не найдены</p>
                )}
            </div>
        </div>
    );
}
