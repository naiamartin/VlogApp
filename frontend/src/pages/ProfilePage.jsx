import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiRequest, getErrorMessage } from "../api.js";
import Person from "../components/Person.jsx";

// Hub: your avatar + the three big buttons.
export default function ProfilePage() {
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [error, setError] = useState("");
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  useEffect(() => {
    apiRequest("/me")
      .then(setProfile)
      .catch((requestError) => {
        setError(getErrorMessage(requestError));
        // Not logged in (or session expired): go to the login page
        if (String(requestError?.message).includes("log in")) navigate("/login");
      });
  }, [navigate]);

  async function logout() {
    setIsLoggingOut(true);
    try {
      await apiRequest("/auth/logout", { method: "POST" });
      navigate("/login");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
      setIsLoggingOut(false);
    }
  }

  return (
    <main className="stage scene">
      <span className="pill top-left">Profile</span>

      <div className="library-layout">
        <aside className="library-profile">
          <Person user={profile} />
        </aside>

        <nav className="menu" aria-label="Profile menu">
          <Link className="wood-btn" to="/friends">Friends</Link>
          <Link className="wood-btn" to="/archive">My archive</Link>
          <button className="wood-btn" type="button" onClick={logout} disabled={isLoggingOut}>
            Log out
          </button>
        </nav>
      </div>

      {error && <p className="archive-status error-message">{error}</p>}
    </main>
  );
}
