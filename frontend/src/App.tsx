import { useEffect, useState } from "react";

const apiBase = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";

type User = {
  id: number;
  fam: string;
  name: string;
  otch: string;
  login: string;
  birthday: string | null;
  role: number;
  phonenumber: string;
};

const roleLabels: Record<number, string> = {
  0: "Просмотр",
  1: "Сотрудник",
  2: "Управляющий",
};

export default function App() {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`${apiBase}/users/`)
      .then((response) => {
        if (!response.ok) throw new Error("Не удалось загрузить список пользователей.");
        return response.json();
      })
      .then((data: User[] | { results: User[] }) => {
        setUsers(Array.isArray(data) ? data : data.results);
      })
      .catch((requestError: Error) => setError(requestError.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <main className="container py-5">
      <div className="row justify-content-center">
        <div className="col-lg-10">
          <p className="text-uppercase text-secondary fw-semibold small mb-2">Cafe team planning</p>
          <h1 className="display-5 fw-bold">Coffee Scheduler</h1>
          <p className="lead text-secondary">A simple place to build and view weekly staff schedules.</p>
          <section className="card shadow-sm mt-4">
            <div className="card-body">
              <h2 className="h5 mb-3">Пользователи</h2>
              {error ? <p className="text-danger" role="alert">{error}</p> : null}
              <div className="table-responsive">
                <table className="table table-striped table-hover align-middle mb-0">
                  <thead>
                    <tr><th>ФИО</th><th>Логин</th><th>Роль</th><th>Телефон</th></tr>
                  </thead>
                  <tbody>
                    {loading ? (
                      <tr><td className="text-secondary" colSpan={4}>Загрузка пользователей…</td></tr>
                    ) : error ? (
                      <tr><td className="text-secondary" colSpan={4}>Список пользователей недоступен.</td></tr>
                    ) : users.length ? users.map((user) => (
                      <tr key={user.id}>
                        <td>{[user.fam, user.name, user.otch].filter(Boolean).join(" ")}</td>
                        <td>{user.login}</td>
                        <td>{roleLabels[user.role] ?? user.role}</td>
                        <td>{user.phonenumber || "—"}</td>
                      </tr>
                    )) : (
                      <tr><td className="text-secondary" colSpan={4}>Пользователей пока нет.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}
