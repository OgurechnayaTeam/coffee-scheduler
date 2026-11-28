
import { useState, type FormEvent } from "react";
import "./LoginPage.css";

type LoginPageProps = {
    onLogin: (token: string) => void;
};

export default function LoginPage({ onLogin }: LoginPageProps) {
    const [login, setLogin] = useState("");
    const [password, setPassword] = useState("");
    const [message, setMessage] = useState("");
    const [pending, setPending] = useState(false);

    async function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (pending) return;
        setPending(true);
        setMessage("");
        try {
            const base = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api";
            const response = await fetch(base.replace(/\/$/, "") + "/login/", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ login, password }),
            });
            if (response.status === 401) {
                setMessage("Неверный логин или пароль.");
                return;
            }
            if (!response.ok) throw new Error();
            const data = await response.json();
            if (typeof data.token !== "string" || !data.token) throw new Error();
            onLogin(data.token);
        } catch {
            setMessage("Не удалось выполнить вход. Проверьте соединение и попробуйте ещё раз.");
        } finally {
            setPending(false);
        }
    }

    return (
        <main className="login-page">
            <form className="login-card" onSubmit={handleSubmit}>
                <h1 className="login-logo">FamilyCoffee</h1>
                <h2 className="login-heading">Авторизация</h2>

                <div className="login-fields">
                    <input
                        type="text"
                        placeholder="Логин"
                        aria-label="Логин"
                        required
                        autoComplete="username"
                        value={login}
                        onChange={(event) => setLogin(event.target.value)}
                    />

                    <div className="password-row">
                        <input
                            type="password"
                            placeholder="Пароль"
                            aria-label="Пароль"
                            required
                            autoComplete="current-password"
                            value={password}
                            onChange={(event) => setPassword(event.target.value)}
                        />

                        <span className="user-icon" aria-hidden="true">
              <img
                  src="/profile.svg"
                  alt="Профиль"
                  className="login-profile-icon"
              />
            </span>
                    </div>
                </div>

                <div className="login-actions">
                    <button type="submit" disabled={pending}>{pending ? "Вход…" : "Войти"}</button>
                    <button
                        type="button"
                        className="forgot-password"
                        onClick={() => setMessage(
                            "Восстановление пароля пока не подключено"
                        )}
                    >
                        Забыли пароль ?
                    </button>


                </div>

                {message && (
                    <p className="login-message" role="status">
                        {message}
                    </p>
                )}
            </form>
        </main>
    );
}
