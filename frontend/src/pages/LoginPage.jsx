import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { apiRequest, getErrorMessage } from "../api.js";

export default function LoginPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function submitLogin(event) {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);

    try {
      const form = new FormData(event.currentTarget);
      await apiRequest("/auth/login", { method: "POST", body: form });
      navigate("/profile");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="stage plain form-stage">
      <section className="auth-card">
        <h1>Log in</h1>
        {searchParams.get("check_email") && (
          <p className="auth-success">Account created. Confirm your email, then log in.</p>
        )}
        {searchParams.get("confirmed") && (
          <p className="auth-success">Email confirmed. Log in now. </p>
        )}
        {error && <p className="auth-error">{error}</p>}

        <form className="auth-form" onSubmit={submitLogin}>
          <label htmlFor="username">Username</label>
          <input id="username" name="username" autoComplete="username" required />

          <label htmlFor="password">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
          />

          <button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "..." : "Submit"}
          </button>
        </form>

        <p className="auth-footer">
          Don&apos;t have an account? <Link to="/register">Register</Link>
        </p>
      </section>
    </main>
  );
}
