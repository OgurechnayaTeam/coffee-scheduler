
import { useState } from "react";
import LoginPage from "./pages/LoginPage";
import SchedulePage from "./pages/SchedulePage";
import UsersPage from "./pages/UsersPage";
import Sidebar from "./components/Sidebar";
import "./pages/SchedulePage.css";

type Page = "schedule" | "users";

export default function App() {
    const [isLoggedIn, setIsLoggedIn] = useState(false);
    const [currentPage, setCurrentPage] = useState<Page>("schedule");

    // Если пользователь не авторизован
    if (!isLoggedIn) {
        return (
            <LoginPage
                onLogin={() => setIsLoggedIn(true)}
            />
        );
    }

    // Если пользователь авторизован
    return (
        <div className="schedule-page">
            <Sidebar
                currentPage={currentPage}
                onNavigate={setCurrentPage}
            />

            {currentPage === "users" ? (
                <UsersPage />
            ) : (
                <SchedulePage />
            )}
        </div>
    );
}

