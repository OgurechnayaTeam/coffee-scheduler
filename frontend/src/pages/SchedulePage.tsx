import { useState } from "react";
import "./SchedulePage.css";
import MonthCalendar from "../components/MonthCalendar";



function calculateShiftHours(shift: string): number {
    if (shift === "Выходной") {
        return 0;
    }

    const [start, end] = shift.split(" - ");

    const [startHours, startMinutes] = start.split(":").map(Number);
    const [endHours, endMinutes] = end.split(":").map(Number);

    const startTotal = startHours * 60 + startMinutes;
    const endTotal = endHours * 60 + endMinutes;

    return (endTotal - startTotal + 1440) % 1440 / 60;
}

const employees = [
    {
        id: 1,
        name: "Иванов Иван",
        position: "Старший бариста",
        role: "barista",
        shifts: [
            "9:00 - 22:00",
            "9:30 - 22:00",
            "Выходной",
            "Выходной",
            "9:00 - 22:00",
            "9:00 - 22:00",
            "Выходной"
        ]
    },
    {
        id: 2,
        name: "Сергеев Антон",
        position: "Бариста",
        role: "barista",
        shifts: [
            "9:30 - 21:00",
            "Выходной",
            "9:00 - 22:00",
            "9:00 - 22:00",
            "Выходной",
            "Выходной",
            "9:00 - 22:00"
        ]
    },
    {
        id: 3,
        name: "Петров Алексей",
        position: "Повар",
        role: "cook",
        shifts: [
            "8:00 - 20:00",
            "8:00 - 20:00",
            "Выходной",
            "8:00 - 20:00",
            "8:00 - 20:00",
            "Выходной",
            "Выходной"
        ]
    }
];


export default function SchedulePage() {
    const [scheduleFilter, setScheduleFilter] = useState("barista");
    const [selectedDate, setSelectedDate] = useState(
        new Date(2026, 9, 5)
    );
    const weekStart = new Date(selectedDate);

    const dayOfWeek = (weekStart.getDay() + 6) % 7;

    weekStart.setDate(weekStart.getDate() - dayOfWeek);

    const weekEnd = new Date(weekStart);
    weekEnd.setDate(weekEnd.getDate() + 6);

    const weekTitle =
        `${weekStart.toLocaleDateString("ru-RU", {
            day: "numeric",
            month: "long"
        })} — ${weekEnd.toLocaleDateString("ru-RU", {
            day: "numeric",
            month: "long"
        })}`;

    const weekDates = Array.from({ length: 7 }, (_, index) => {
        const date = new Date(weekStart);
        date.setDate(weekStart.getDate() + index);
        return date;
    });

    const weekDays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];


    const filteredEmployees = employees.filter((employee) => {
        if (scheduleFilter === "all") {
            return true;
        }

        if (scheduleFilter === "personal") {
            return employee.id === 1;
        }

        return employee.role === scheduleFilter;
    });

    const allShifts = filteredEmployees.flatMap(
        (employee) => employee.shifts
    );

    const workingShifts = allShifts.filter(
        (shift) => shift !== "Выходной"
    );

    const totalShifts = workingShifts.length;

    const totalHours = workingShifts.reduce(
        (sum, shift) => sum + calculateShiftHours(shift),
        0
    );



    return (
        <div className="schedule-content">

        <header className="schedule-header">
                    <h1>Расписание</h1>

                    <div className="header-actions">
                        <button aria-label="Уведомления">
                            ♧
                        </button>
                        <button aria-label="Профиль">
                            <img
                                src="/profile.svg"
                                alt=""
                                className="profile-icon"
                            />
                        </button>
                    </div>
                </header>

                <main className="schedule-main">
                    <section className="schedule-left">
                        <div className="placeholder-card">
                            <MonthCalendar
                                selectedDate={selectedDate}
                                onDateSelect={setSelectedDate}
                            />
                        </div>

                        <div className="placeholder-card">

                            <div className="schedule-filters">
                                <h3>Расписание</h3>

                                <label>
                                    <input
                                        type="radio"
                                        name="schedule-filter"
                                        value="all"
                                        checked={scheduleFilter === "all"}
                                        onChange={() => setScheduleFilter("all")}
                                    />
                                    Общее
                                </label>

                                <label>
                                    <input
                                        type="radio"
                                        name="schedule-filter"
                                        value="personal"
                                        checked={scheduleFilter === "personal"}
                                        onChange={() => setScheduleFilter("personal")}
                                    />
                                    Личное
                                </label>

                                <label>
                                    <input
                                        type="radio"
                                        name="schedule-filter"
                                        value="barista"
                                        checked={scheduleFilter === "barista"}
                                        onChange={() => setScheduleFilter("barista")}
                                    />
                                    Бариста
                                </label>

                                <label>
                                    <input
                                        type="radio"
                                        name="schedule-filter"
                                        value="cook"
                                        checked={scheduleFilter === "cook"}
                                        onChange={() => setScheduleFilter("cook")}
                                    />
                                    Поваров
                                </label>
                            </div>

                        </div>



                        <div className="placeholder-card statistics-card">
                            <div className="statistics-line">
                                <span>Смен на неделе :</span>
                                <strong>{totalShifts}</strong>
                            </div>

                            <div className="statistics-line">
                                <span>Общее количество часов :</span>
                                <strong>
                                    {totalHours.toLocaleString("ru-RU", {
                                        maximumFractionDigits: 1
                                    })}
                                </strong>
                            </div>

                            <div className="statistics-line">
                                <span>Запрос на обмен:</span>
                                <strong className="statistics-requests">0</strong>
                            </div>
                        </div>

                    </section>

                    <section className="schedule-right">
                        <div className="schedule-toolbar">
                            <span>{weekTitle}</span>
                            <input
                                type="search"
                                placeholder="Поиск"
                            />
                        </div>


                        <div className="schedule-table">
                            <div className="schedule-grid">

                                <div className="schedule-grid-empty" />

                                {weekDates.map((date, index) => (
                                    <div className="schedule-day-header" key={index}>
                                        <strong>{String(date.getDate()).padStart(2, "0")}</strong>
                                        <span>{weekDays[index]}</span>
                                    </div>
                                ))}
                                
                                {filteredEmployees.length === 0 && (
                                    <p className="schedule-empty">
                                        Сотрудники не найдены
                                    </p>
                                )}
                                
                                {filteredEmployees.map((employee) => (
                                    <div className="schedule-row" key={employee.id}>

                                        <div className="employee-info">
                                            <strong>{employee.name}</strong>
                                            <span>{employee.position}</span>
                                        </div>

                                        {employee.shifts.map((shift, index) => (
                                            <div
                                                className={
                                                    "shift-cell " +
                                                    (shift === "Выходной"
                                                        ? "shift-off"
                                                        : "shift-work")
                                                }
                                                key={index}
                                            >
                                                {shift}
                                            </div>
                                        ))}

                                    </div>
                                ))}
                            </div>
                        </div>

                    </section>
                </main>

            </div>
    );
}
