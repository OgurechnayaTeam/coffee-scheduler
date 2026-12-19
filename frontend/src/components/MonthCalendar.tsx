import "./MonthCalendar.css";

type MonthCalendarProps = {
    selectedDate: Date;
    shiftDates: Set<string>;
    wishDates: Set<string>;
    onDateSelect: (date: Date) => void;
};

export default function MonthCalendar({
                                          selectedDate, shiftDates, wishDates,
                                          onDateSelect
                                      }: MonthCalendarProps) {
    const currentDate = selectedDate;
    const monthName = currentDate.toLocaleDateString("ru-RU", {
        month: "long",
        year: "numeric"
    });
    const weekDays = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];

    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();

    const daysInMonth = new Date(year, month + 1, 0).getDate();

    const firstDayOfWeek = (new Date(year, month, 1).getDay() + 6) % 7;


    function nextMonth() {
        const newDate = new Date(
            currentDate.getFullYear(),
            currentDate.getMonth() + 1,
            1
        );

        onDateSelect(newDate);
    }

    function previousMonth() {
        const newDate = new Date(
            currentDate.getFullYear(),
            currentDate.getMonth() - 1,
            1
        );

        onDateSelect(newDate);
    }
    

    function selectDay(day: number) {
        onDateSelect(new Date(year, month, day));
    }

    function isSelectedWeek(day: number) {
        const date = new Date(year, month, day);

        const selectedMonday = new Date(selectedDate);
        const dayOfWeek = (selectedMonday.getDay() + 6) % 7;

        selectedMonday.setDate(
            selectedMonday.getDate() - dayOfWeek
        );

        const selectedSunday = new Date(selectedMonday);
        selectedSunday.setDate(selectedSunday.getDate() + 6);

        return date >= selectedMonday && date <= selectedSunday;
    }

    return (
        <div className="month-calendar">
            <div className="month-calendar-header">
                <h2>{monthName}</h2>

                <div>
                    <button onClick={previousMonth} aria-label="Предыдущий месяц">
                        ←
                    </button>

                    <button onClick={nextMonth} aria-label="Следующий месяц">
                        →
                    </button>
                </div>
            </div>

            <div className="month-calendar-grid">
                {weekDays.map((day) => (
                    <span className="weekday" key={day}>
                    {day}
                </span>
                ))}

                {Array.from({ length: firstDayOfWeek }).map((_, index) => (
                    <span key={`empty-${index}`} />
                ))}


                {Array.from({ length: daysInMonth }).map((_, index) => {
                    const day = index + 1;

                    const selected = isSelectedWeek(day);
                    const date = new Date(year, month, day);
                    const dayOfWeek = (date.getDay() + 6) % 7;

                    const key = date.toLocaleDateString("sv-SE");
                    const shift = shiftDates.has(key);
                    const wish = wishDates.has(key);
                    const label = [date.toLocaleDateString("ru-RU"), shift && "Смена", wish && "Пожелание"]
                        .filter(Boolean).join(", ");
                    const weekStart = selected && dayOfWeek === 0;
                    const weekEnd = selected && dayOfWeek === 6;

                    return (
                        <button
                            key={day}
                            title={label}
                            aria-label={label}
                            aria-pressed={day === selectedDate.getDate()}
                            className={
                                "calendar-day" +
                                (selected ? " selected-week" : "") +
                                (weekStart ? " week-start" : "") +
                                (weekEnd ? " week-end" : "")
                            }
                            onClick={() => selectDay(day)}
                        >
                            {day}
                            <span className="day-marks">
                                {shift && <i className="shift-mark" />}
                                {wish && <i className="wish-mark" />}
                            </span>
                        </button>
                    );
                })}

            </div>
            <div className="calendar-key">
                <span><i className="shift-mark" /> Смена</span>
                <span><i className="wish-mark" /> Пожелание</span>
            </div>
        </div>
    );
}