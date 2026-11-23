import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest, getErrorMessage } from "../api.js";
import TrimmedImg from "../components/TrimmedImg.jsx";

export default function GroupPage() {
  const [friends, setFriends] = useState([]);
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [failedPictureIds, setFailedPictureIds] = useState(() => new Set());
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    apiRequest("/users")
      .then(setFriends)
      .catch((requestError) => setError(getErrorMessage(requestError)))
      .finally(() => setIsLoading(false));
  }, []);

  function moveSelection(direction) {
    if (friends.length === 0) return;
    setSelectedIndex((index) => (index + direction + friends.length) % friends.length);
  }

  const selectedFriend = friends[selectedIndex];

  const visibleFriends = friends.length > 1
    ? [-1, 0, 1].map((offset) =>
        friends[(selectedIndex + offset + friends.length) % friends.length]
      )
    : friends;

  return (
    <main className="stage scene library">
      <Link className="pill top-left" to="/profile" aria-label="Back to profile">
        <span>&#8249;</span> Profile
      </Link>

      <h1 className="title">
        choose your <strong>friend</strong>
      </h1>

      <button className="arrow arrow-left" type="button" aria-label="Previous friend" onClick={() => moveSelection(-1)}>
        &#8249;
      </button>
      <button className="arrow arrow-right" type="button" aria-label="Next friend" onClick={() => moveSelection(1)}>
        &#8250;
      </button>

      <div className="carousel">
        {visibleFriends.map((friend, position) => (
          <div
            className={`person person-${visibleFriends.length === 1 ? "center" : ["left", "center", "right"][position]} ${friend.picture && !failedPictureIds.has(friend.id) ? "has-picture" : ""}`}
            key={`${friend.id}-${position}`}
          >
            {friend.picture && !failedPictureIds.has(friend.id) && (
              <TrimmedImg
                src={friend.picture}
                alt={friend.username}
                onError={() => setFailedPictureIds((ids) => new Set(ids).add(friend.id))}
              />
            )}
          </div>
        ))}
      </div>

      {selectedFriend && (
        <Link className="pill name-button" to={`/friend?userId=${selectedFriend.id}`}>
          {selectedFriend.username}
        </Link>
      )}

      {isLoading && <p className="data-message">Loading users...</p>}
      {error && <p className="data-message error-message">{error}</p>}
      {!isLoading && !error && friends.length === 0 && (
        <p className="data-message">No other users registered yet.</p>
      )}
    </main>
  );
}
