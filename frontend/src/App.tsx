import { FormEvent, useState } from "react";

export default function App() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("Sign-in is not connected yet. Please contact your manager for access.");
  }

  return (
    <main className="login-page">
      <section className="login-card" aria-labelledby="login-title">
        <a className="brand" href="/" aria-label="Coffee Scheduler home">
          <span className="brand-mark" aria-hidden="true">☕</span>
          <span>Coffee Scheduler</span>
        </a>
        <div className="login-heading">
          <p className="eyebrow">YOUR TEAM, IN SYNC</p>
          <h1 id="login-title">Welcome back</h1>
          <p>Sign in to view your schedule and manage your team.</p>
        </div>
        <form onSubmit={handleSubmit}>
          <label htmlFor="email">Email address</label>
          <input id="email" type="email" autoComplete="username" placeholder="you@cafename.com" value={email} onChange={(event) => setEmail(event.target.value)} required />
          <div className="password-label">
            <label htmlFor="password">Password</label>
            <a href="mailto:manager@cafename.com?subject=Password%20help">Forgot password?</a>
          </div>
          <input id="password" type="password" autoComplete="current-password" placeholder="Enter your password" value={password} onChange={(event) => setPassword(event.target.value)} required />
          <button type="submit">Sign in</button>
          {message && <p className="form-message" role="status">{message}</p>}
        </form>
        <p className="login-footer">Need an account? <a href="mailto:manager@cafename.com?subject=Coffee%20Scheduler%20account">Ask your manager</a></p>
      </section>
      <p className="page-note">Made for the people who make your coffee.</p>
    </main>
  );
}
