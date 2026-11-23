import { Link, Navigate, Route, Routes } from "react-router-dom";
import AddEntryPage from "./pages/AddEntryPage.jsx";
import BlogPage from "./pages/BlogPage.jsx";
import EditProfilePage from "./pages/EditProfilePage.jsx";
import FriendPage from "./pages/FriendPage.jsx";
import GroupPage from "./pages/GroupPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import ProfilePage from "./pages/ProfilePage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";

export default function App() {
  return (
    // React owns every screen; FastAPI is used only through the API client.
    <Routes>
      <Route path="/" element={<Navigate to="/login" replace />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      {/* Your side: profile hub -> archive (shelf) -> new entry / edit profile */}
      <Route path="/profile" element={<ProfilePage />} />
      <Route path="/profile/edit" element={<EditProfilePage />} />
      <Route path="/archive" element={<FriendPage isOwnProfile />} />
      <Route path="/entries/new" element={<AddEntryPage />} />

      {/* Friends side: choose a friend -> their shelf -> an entry */}
      <Route path="/friends" element={<GroupPage />} />
      <Route path="/friend" element={<FriendPage />} />
      <Route path="/blog/:blogId" element={<BlogPage />} />

      <Route
        path="*"
        element={
          <main className="stage plain not-found">
            <h1>Page not found</h1>
            <Link to="/profile">Back to your profile</Link>
          </main>
        }
      />
    </Routes>
  );
}
