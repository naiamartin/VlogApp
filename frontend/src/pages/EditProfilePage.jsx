import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiRequest, getErrorMessage } from "../api.js";

export default function EditProfilePage() {
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    let isActive = true;

    apiRequest("/me")
      .then((user) => {
        if (!isActive) return;
        setProfile(user);
        setUsername(user.username);
        setEmail(user.email);
      })
      .catch((requestError) => {
        if (isActive) setError(getErrorMessage(requestError));
      });

    return () => {
      isActive = false;
    };
  }, []);

  async function saveProfile(event) {
    event.preventDefault();
    setError("");
    setIsSaving(true);

    const form = new FormData(event.currentTarget);
    const password = form.get("password");
    const picture = form.get("picture");

    try {
      const body = { username: username.trim(), email: email.trim() };
      if (password) body.password = password; // empty = keep the current one

      await apiRequest("/me", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });

      // Optional new avatar (can take a few seconds: background removal)
      if (picture && picture.size > 0) {
        const photo = new FormData();
        photo.append("picture", picture);
        await apiRequest("/me/picture", { method: "PUT", body: photo });
      }

      navigate("/profile");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <main className="stage plain form-stage">
      <Link className="pill top-left" to="/profile">
        <span>&#8249;</span> Profile
      </Link>

      <section className="auth-card">
        <h1>Update</h1>
        {error && <p className="auth-error">{error}</p>}

        <form className="auth-form" onSubmit={saveProfile}>
          <label htmlFor="email">Email</label>
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            disabled={!profile || isSaving}
          />

          <label htmlFor="username">Username</label>
          <input
            id="username"
            name="username"
            autoComplete="username"
            maxLength={100}
            required
            value={username}
            onChange={(event) => setUsername(event.target.value)}
            disabled={!profile || isSaving}
          />

          <label htmlFor="password">New password (optional)</label>
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            disabled={!profile || isSaving}
          />

          <label htmlFor="picture">Avatar picture (optional)</label>
          <input
            id="picture"
            name="picture"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            disabled={!profile || isSaving}
          />

          <button type="submit" disabled={!profile || isSaving}>
            {isSaving ? "Saving..." : "Submit"}
          </button>
        </form>
      </section>
    </main>
  );
}
