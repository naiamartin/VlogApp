import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiRequest, getErrorMessage } from "../api.js";

export default function RegisterPage() {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function submitRegistration(event) {
    event.preventDefault();
    setError("");
    setIsSubmitting(true);

    try {
      const form = new FormData(event.currentTarget);
      await apiRequest("/auth/register", { method: "POST", body: form });
      navigate("/login?check_email=true");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="stage plain form-stage">
      <section className="auth-card">
        <h1>Register</h1>
        {error && <p className="auth-error">{error}</p>}

        <form className="auth-form" onSubmit={submitRegistration}>
          <label htmlFor="email">Email</label>
          <input id="email" name="email" type="email" autoComplete="email" required />

          <label htmlFor="username">Username</label>
          <input id="username" name="username" autoComplete="username" required />

          <label htmlFor="password">Password</label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
          />

          <label htmlFor="picture">Avatar picture</label>
          <input
            id="picture"
            name="picture"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            required
          />

          <button type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Creating (can take a few seconds)..." : "Submit"}
          </button>
        </form>

        <p className="auth-footer">
          Already have an account? <Link to="/login">Log in</Link>
        </p>
      </section>
    </main>
  );
}
