import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { apiRequest, getErrorMessage } from "../api.js";
import Person from "../components/Person.jsx";

function formatDate(value) {
  if (!value) return "";

  const [year, month, day] = value.split("-");
  return new Date(Number(year), Number(month) - 1, Number(day)).toLocaleDateString(
    "en-GB",
    { day: "numeric", month: "long", year: "numeric" },
  );
}

export default function BlogPage() {
  const { blogId } = useParams();
  const [searchParams] = useSearchParams();
  const userId = searchParams.get("userId");
  const fromMe = searchParams.get("from") === "me";

  const [entry, setEntry] = useState(null); // includes entry.user (the owner)
  const [error, setError] = useState("");

  useEffect(() => {
    let isActive = true;

    async function loadEntry() {
      try {
        if (!userId) throw new Error("The entry owner is missing.");
        // ONE request: the entry and its owner.
        const blog = await apiRequest(`/users/${userId}/blogs/${blogId}`);
        if (isActive) setEntry(blog);
      } catch (requestError) {
        if (isActive) setError(getErrorMessage(requestError));
      }
    }

    loadEntry();
    return () => {
      isActive = false;
    };
  }, [blogId, userId]);

  const owner = entry?.user;
  const backTo = fromMe ? "/archive" : `/friend?userId=${userId}`;

  return (
    <main className="stage plain">
      <Link className="pill top-left" to={backTo} aria-label="Back to library">
        <span>&#8249;</span> {owner?.username || ""}
      </Link>

      <div className="entry-layout">
        <aside className="library-profile">
          {/* OOTD (avatar-style cut-out of that day's outfit); otherwise the avatar stays */}
          <Person user={entry?.picture ? { ...owner, picture: entry.picture } : owner} />
        </aside>

        <div className="page-scroll">
          <article className="paper">
            <p className="paper-date">{formatDate(entry?.entry_date)}</p>
            <h1 className="paper-title">{entry?.title || ""}</h1>

            {error ? (
              <p className="paper-text error-message">{error}</p>
            ) : entry ? (
              <p className="paper-text">{entry.text}</p>
            ) : (
              <p className="paper-text">Loading entry...</p>
            )}
          </article>
        </div>
      </div>
    </main>
  );
}
