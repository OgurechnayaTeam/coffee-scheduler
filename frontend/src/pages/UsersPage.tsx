
import { useState } from "react";
import "./UsersPage.css";
import UserDetailsPage from "./UserDetailsPage";
import type { Employee } from "./UserDetailsPage";

const employees: Employee[] = [
    {
        id: 1,
        name: "Иванов Иван Иванович",
        position: "Бариста",
        status: "active"
    },
    {
        id: 2,
        name: "Сергеев Антон Сергеевич",
        position: "Бариста",
        status: "vacation"
    },
    {
        id: 3,
        name: "Петров Алексей Петрович",
        position: "Повар",
        status: "active"
    }
];

export default function UsersPage() {
    const [users, setUsers] = useState<Employee[]>(employees);

    const [selectedEmployee, setSelectedEmployee] =
        useState<Employee | null>(null);

    const [search, setSearch] = useState("");
    const [onlyActive, setOnlyActive] = useState(false);

    // Фильтруем сотрудников по имени и статусу
    const filteredEmployees = users.filter((employee) => {
        const matchesSearch = employee.name
            .toLowerCase()
            .includes(search.toLowerCase());

        const matchesStatus =
            !onlyActive || employee.status === "active";

        return matchesSearch && matchesStatus;
    });

    // Сохраняем изменения сотрудника
    function handleSave(updatedEmployee: Employee) {
        setUsers((previousUsers) =>
            previousUsers.map((employee) =>
                employee.id === updatedEmployee.id
                    ? updatedEmployee
                    : employee
            )
        );

        setSelectedEmployee(null);
    }

    // Если выбрали сотрудника, показываем его карточку
    if (selectedEmployee) {
        return (
            <UserDetailsPage
                employee={selectedEmployee}
                onBack={() => setSelectedEmployee(null)}
                onSave={handleSave}
            />
        );
    }

    // Иначе показываем список сотрудников
    return (
        <div className="users-page">
            <header className="users-header">
                <h1>Пользователи</h1>
            </header>

            <div className="users-toolbar">
                <input
                    type="search"
                    placeholder="Поиск"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                />

                <label className="users-active-filter">
                    Только активные
                    <input
                        type="checkbox"
                        checked={onlyActive}
                        onChange={(event) =>
                            setOnlyActive(event.target.checked)
                        }
                    />
                </label>

                <button className="users-add-button">
                    + Добавить
                </button>
            </div>

            <div className="users-table">
                <div className="users-table-heading">
                    <span>Сотрудники</span>
                    <span>Статус</span>
                    <span>Действия</span>
                </div>

                {filteredEmployees.map((employee) => (
                    <div className="users-row" key={employee.id}>
                        <div className="users-employee">
                            <div className="users-avatar">
                                {employee.name
                                    .split(" ")
                                    .slice(0, 2)
                                    .map((part) => part[0])
                                    .join("")}
                            </div>

                            <div className="users-employee-info">
                                <button
                                    type="button"
                                    className="users-name-button"
                                    onClick={() =>
                                        setSelectedEmployee(employee)
                                    }
                                >
                                    {employee.name}
                                </button>

                                <span>{employee.position}</span>
                            </div>
                        </div>

                        <div>
                            <span
                                className={
                                    "users-status " +
                                    (employee.status === "active"
                                        ? "users-status-active"
                                        : "users-status-vacation")
                                }
                            >
                                {employee.status === "active"
                                    ? "Активен"
                                    : "В отпуске"}
                            </span>
                        </div>

                        <button
                            className="users-action-button"
                            aria-label={`Действия: ${employee.name}`}
                        >
                            ⋮
                        </button>
                    </div>
                ))}

                {filteredEmployees.length === 0 && (
                    <p className="users-empty">
                        Сотрудники не найдены
                    </p>
                )}
            </div>
        </div>
    );
}
