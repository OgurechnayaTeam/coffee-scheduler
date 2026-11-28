
type SidebarProps = {
    currentPage: "schedule" | "users";
    onLogout: () => void;
    onNavigate: (page: "schedule" | "users") => void;
};

export default function Sidebar({
                                    currentPage,
                                    onNavigate,
                                    onLogout
                                }: SidebarProps) {
    return (
        <aside className="schedule-sidebar">
            <div className="sidebar-logo">
                <img
                    src="/coffee-cup.svg"
                    alt="FamilyCoffee"
                    className="sidebar-logo-icon"
                />
            </div>

            <button className="sidebar-button" aria-label="Меню">
                ☰
            </button>

            <button
                className={
                    "sidebar-button " +
                    (currentPage === "schedule" ? "active" : "")
                }
                onClick={() => onNavigate("schedule")}
                aria-label="Расписание"
            >
                <img
                    src="/coffee.svg"
                    alt=""
                    className="sidebar-icon"
                />
            </button>

            <button
                className={
                    "sidebar-button " +
                    (currentPage === "users" ? "active" : "")
                }
                onClick={() => onNavigate("users")}
                aria-label="Пользователи"
            >
                <img
                    src="/users.svg"
                    alt=""
                    className="sidebar-icon"
                />
            </button>

            <button onClick={onLogout} className="sidebar-button logout" aria-label="Выход">
                <img
                    src="/exit.svg"
                    alt=""
                    className="sidebar-icon"
                />
            </button>
        </aside>
    );
}
