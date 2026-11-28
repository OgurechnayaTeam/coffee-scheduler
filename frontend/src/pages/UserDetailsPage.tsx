
import { useState } from "react";
import "./UserDetailsPage.css";

export type Employee = {
    id: number;
    name: string;
    position: string;
    status: string;
    role?: string;
    login?: string;
};

type UserDetailsPageProps = {
    employee: Employee;
    onBack: () => void;
    onSave: (employee: Employee) => void;
};

export default function UserDetailsPage({
                                            employee,
                                            onBack,
                                            onSave
                                        }: UserDetailsPageProps) {
    const nameParts = employee.name.split(" ");

    const [lastName, setLastName] = useState(nameParts[0] || "");
    const [firstName, setFirstName] = useState(nameParts[1] || "");
    const [middleName, setMiddleName] = useState(nameParts[2] || "");
    const [position, setPosition] = useState(employee.position);
    const [role, setRole] = useState(employee.role || "Бариста");
    const [login, setLogin] = useState(employee.login || "");
    const [password, setPassword] = useState("");

    function handleSave(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();

        onSave({
            ...employee,
            name: [lastName, firstName, middleName]
                .filter(Boolean)
                .join(" "),
            position,
            role,
            login
        });
    }

    return (
        <div className="user-details-page">
            <header className="user-details-header">
                <h1>Данные пользователя</h1>

                <button type="button" onClick={onBack}>
                    ← Список пользователей
                </button>
            </header>

            <form className="user-details-card" onSubmit={handleSave}>
                <div className="user-details-person">
                    <div className="user-details-avatar">
                        {lastName.charAt(0)}
                        {firstName.charAt(0)}
                    </div>

                    <div>
                        <h2>
                            {lastName} {firstName} {middleName}
                        </h2>
                        <p>{position}</p>
                    </div>
                </div>

                <div className="user-details-fields">
                    <label>
                        Фамилия
                        <input
                            value={lastName}
                            onChange={(e) => setLastName(e.target.value)}
                            required
                        />
                    </label>

                    <label>
                        Имя
                        <input
                            value={firstName}
                            onChange={(e) => setFirstName(e.target.value)}
                            required
                        />
                    </label>

                    <label>
                        Отчество
                        <input
                            value={middleName}
                            onChange={(e) => setMiddleName(e.target.value)}
                        />
                    </label>

                    <label>
                        Должность
                        <select
                            value={position}
                            onChange={(e) => setPosition(e.target.value)}
                        >
                            <option>Бариста</option>
                            <option>Старший бариста</option>
                            <option>Повар</option>
                            <option>Управляющий</option>
                        </select>
                    </label>

                    <label>
                        Роль
                        <select
                            value={role}
                            onChange={(e) => setRole(e.target.value)}
                        >
                            <option>Бариста</option>
                            <option>Управляющий</option>
                            <option>Администратор</option>
                        </select>
                    </label>
                </div>

                <div className="user-details-credentials">
                    <label>
                        Логин
                        <input
                            value={login}
                            onChange={(e) => setLogin(e.target.value)}
                        />
                    </label>

                    <label>
                        Новый пароль
                        <input
                            type="password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                            placeholder="Оставьте пустым"
                        />
                    </label>
                </div>

                <div className="user-details-buttons">
                    <button type="button" onClick={onBack}>
                        Отмена
                    </button>

                    <button type="submit">
                        Сохранить
                    </button>
                </div>
            </form>
        </div>
    );
}
