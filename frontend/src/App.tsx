import { Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import LoginPage from "./pages/LoginPage";

// Placeholder pages for now
function AllFeedPage() {
  return (
    <div>
      <h1>All Feed</h1>
      <p>Timeline coming soon...</p>
    </div>
  );
}

function FeedPage() {
  return (
    <div>
      <h1>Feed</h1>
    </div>
  );
}

function LabPage() {
  return (
    <div>
      <h1>Lab</h1>
    </div>
  );
}

function SettingsPage() {
  return (
    <div>
      <h1>Settings</h1>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<AllFeedPage />} />
        <Route path="/feeds/:feedId" element={<FeedPage />} />
        <Route path="/labs/:labId" element={<LabPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}
