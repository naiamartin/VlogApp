import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiRequest, getErrorMessage } from "../api.js";

export default function AddEntryPage() {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [savedId, setSavedId] = useState(null); // set once the entry exists

  async function saveEntry(event) {
    event.preventDefault();
    setError("");
    setIsSaving(true);

    const form = new FormData(event.currentTarget);
    const picture = form.get("picture");

    try {
      // 1) the entry itself (skipped when only retrying the photo)
      let entryId = savedId;
      if (!entryId) {
        const entry = await apiRequest("/entries", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ title: form.get("title"), text: form.get("text") }),
        });
        entryId = entry.id;
        setSavedId(entryId);
      }

      // 2) the optional OOTD photo
      if (picture && picture.size > 0) {
        const photo = new FormData();
        photo.append("picture", picture);
        try {
          await apiRequest(`/entries/${entryId}/picture`, { method: "POST", body: photo });
        } catch (photoError) {
          // The entry is saved (only one per day), so offer to retry the photo.
          setError(`Entry saved, but the photo failed: ${getErrorMessage(photoError)}`);
          return;
        }
      }

      navigate("/archive");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <main className="stage plain">
      <Link className="pill top-left" to="/archive">
        <span>&#8249;</span> Archive
      </Link>

      <form className="paper entry-form" onSubmit={saveEntry}>
        {error && <p className="auth-error">{error}</p>}

        <div className="entry-form-grid">
          <div className="entry-form-main">
            <label htmlFor="title">Title:</label>
            <input id="title" name="title" maxLength={200} required readOnly={Boolean(savedId)} />

            <label htmlFor="text">Text:</label>
            <textarea id="text" name="text" rows={10} required readOnly={Boolean(savedId)} />
          </div>

          <div className="entry-form-side">
            <label htmlFor="picture">OOTD:</label>
            <input
              id="picture"
              name="picture"
              type="file"
              accept="image/jpeg,image/png,image/webp"
            />
            <p className="hint">*Optional pic: a photo of your outfit. The background is removed automatically. If nothing is uploaded, your avatar stays.</p>
          </div>
        </div>

        <button className="submit-btn" type="submit" disabled={isSaving}>
          {isSaving
            ? "Saving (a photo takes a few seconds)..."
            : savedId
              ? "Retry photo"
              : "Save entry"}
        </button>
        {savedId && (
          <Link className="submit-btn secondary-btn" to="/archive">Skip photo</Link>
        )}
      </form>
    </main>
  );
}
