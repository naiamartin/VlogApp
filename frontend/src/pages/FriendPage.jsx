import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { apiRequest, getErrorMessage } from "../api.js";
import Person from "../components/Person.jsx";

const bookColours = ["magenta", "green", "yellow", "pink", "blue"];

// Used for BOTH shelves: yours (/archive) and a friend's (/friend?userId=).
export default function FriendPage({ isOwnProfile = false }) {
  const [searchParams] = useSearchParams();
  const requestedUserId = searchParams.get("userId");

  const [profile, setProfile] = useState(null);
  const [blogs, setBlogs] = useState([]);
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let isActive = true;

    async function loadLibrary() {
      setIsLoading(true);
      setError("");

      try {
        if (!isOwnProfile && !requestedUserId) {
          throw new Error("No user was selected.");
        }

        // ONE request returns the profile and the shelf together.
        const path = isOwnProfile
          ? "/users/me/library"
          : `/users/${requestedUserId}/library`;
        const library = await apiRequest(path);

        if (isActive) {
          setProfile(library.user);
          setBlogs(library.entries);
        }
      } catch (requestError) {
        if (isActive) setError(getErrorMessage(requestError));
      } finally {
        if (isActive) setIsLoading(false);
      }
    }

    loadLibrary();
    return () => {
      isActive = false;
    };
  }, [isOwnProfile, requestedUserId]);

  const from = isOwnProfile ? "&from=me" : "";

  return (
    <main className="stage scene">
      {isOwnProfile ? (
        <Link className="pill top-left" to="/profile">
          <span>&#8249;</span> Archive
        </Link>
      ) : (
        <Link className="pill top-left" to="/friends" aria-label="Back to friends">
          <span>&#8249;</span> {profile?.username || ""}
        </Link>
      )}

      <div className="library-layout">
        <aside className={isOwnProfile ? "menu" : "library-profile"}>
          {isOwnProfile ? (
            <>
              <Link className="wood-btn" to="/entries/new">New entry</Link>
              <Link className="wood-btn" to="/profile/edit">Edit profile</Link>
            </>
          ) : (
            <Person user={profile} />
          )}
        </aside>

        <section
          className="bookcase"
          aria-label={`${profile?.username || "User"}'s library`}
        >
          <div className="shelves">
            {blogs.map((entry, index) => (
              <Link
                className={`book ${bookColours[index % bookColours.length]}`}
                key={entry.id}
                title={`${entry.title} · ${entry.entry_date}`}
                to={`/blog/${entry.id}?userId=${profile.id}${from}`}
              >
                <span>{entry.title}</span>
              </Link>
            ))}

            {!isLoading && !error && blogs.length === 0 && (
              <p className="empty-archive">No entries yet.</p>
            )}
          </div>
        </section>
      </div>

      {isLoading && <p className="archive-status">Loading...</p>}
      {error && <p className="archive-status error-message">{error}</p>}
    </main>
  );
}
