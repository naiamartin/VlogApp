import { useState } from "react";
import TrimmedImg from "./TrimmedImg.jsx";

// The user's cut-out picture, or a grey silhouette if there is none / it fails.
export default function Person({ user }) {
  const [failed, setFailed] = useState(false);

  if (user?.picture && !failed) {
    return (
      <TrimmedImg
        className="profile-person"
        src={user.picture}
        alt={`${user.username}'s picture`}
        onError={() => setFailed(true)}
      />
    );
  }

  return (
    <div className="profile-person-placeholder" aria-hidden="true">
      <span />
    </div>
  );
}
