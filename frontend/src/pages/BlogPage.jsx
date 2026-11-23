import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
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
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const userId = searchParams.get("userId");
  const fromMe = searchParams.get("from") === "me";

  const [entry, setEntry] = useState(null); // includes entry.user (the owner)
  const [error, setError] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const [draft, setDraft] = useState({ title: "", text: "" });
  const [isBusy, setIsBusy] = useState(false);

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

  function startEditing() {
    setDraft({ title: entry.title, text: entry.text });
    setError("");
    setIsEditing(true);
  }

  async function saveEdit() {
    setIsBusy(true);
    setError("");
    try {
      const saved = await apiRequest(`/entries/${blogId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(draft),
      });
      setEntry((current) => ({ ...current, title: saved.title, text: saved.text }));
      setIsEditing(false);
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setIsBusy(false);
    }
  }

  async function deleteEntry() {
    if (!window.confirm("Delete this entry? This cannot be undone.")) return;
    setIsBusy(true);
    setError("");
    try {
      await apiRequest(`/entries/${blogId}`, { method: "DELETE" });
      navigate("/archive");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
      setIsBusy(false);
    }
  }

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
            {entry?.is_owner && (
              <div className="entry-actions">
                {isEditing ? (
                  <>
                    <button className="pill" type="button" onClick={saveEdit} disabled={isBusy}>Save</button>
                    <button className="pill" type="button" onClick={() => setIsEditing(false)} disabled={isBusy}>Cancel</button>
                  </>
                ) : (
                  <>
                    {entry.editable && (
                      <button className="pill" type="button" onClick={startEditing} disabled={isBusy}>Edit</button>
                    )}
                    <button className="pill danger" type="button" onClick={deleteEntry} disabled={isBusy}>Delete</button>
                  </>
                )}
              </div>
            )}

            <p className="paper-date">{formatDate(entry?.entry_date)}</p>

            {isEditing ? (
              <>
                <input
                  className="paper-title paper-input"
                  value={draft.title}
                  maxLength={200}
                  onChange={(event) => setDraft({ ...draft, title: event.target.value })}
                />
                <textarea
                  className="paper-text paper-input"
                  rows={10}
                  value={draft.text}
                  onChange={(event) => setDraft({ ...draft, text: event.target.value })}
                />
              </>
            ) : (
              <h1 className="paper-title">{entry?.title || ""}</h1>
            )}

            {error ? (
              <p className="paper-text error-message">{error}</p>
            ) : isEditing ? null : entry ? (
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