
import { useState, type FormEvent } from "react";
import "./LoginPage.css";

type LoginPageProps = {
    onLogin: () => void;
};

export default function LoginPage({ onLogin }: LoginPageProps) {
    const [login, setLogin] = useState("");
    const [password, setPassword] = useState("");
    const [message, setMessage] = useState("");
    const [showErrorModal, setShowErrorModal] = useState(false); // Не правильные данные // 

    function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault();

        if (login === "admin" && password === "1234") {
            setShowErrorModal(false);
            onLogin();
        } else {
            setShowErrorModal(true);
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
                        autoComplete="username"
                        value={login}
                        onChange={(event) => setLogin(event.target.value)}
                    />

                    <div className="password-row">
                        <input
                            type="password"
                            placeholder="Пароль"
                            aria-label="Пароль"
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
                    <button type="submit">Войти</button>
                    <button
                        type="button"
                        className="forgot-password"
                        onClick={() => setMessage(
                            "Восстановление пароля пока не подключено"
                        )}
                    >
                        Забыли пароль ?
                    </button>

                    {showErrorModal && (
                        <div className="login-modal-overlay">
                            <div
                                className="login-error-modal"
                                role="alertdialog"
                                aria-modal="true"
                                aria-labelledby="login-error-title"
                            >
                                <p id="login-error-title">
                                    Если вы забыли данные от вашей учетной записи,
                                    нужно обратиться к управляющему для восстановления
                                    доступа учетной записи.
                                    <br />
                                    Управляющий: Иванов Иван Иванович
                                    <br />
                                    Контакты: +7 900-000-00-00
                                </p>

                                <button
                                    type="button"
                                    onClick={() => setShowErrorModal(false)}
                                >
                                    Ок
                                </button>
                            </div>
                        </div>
                    )}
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
