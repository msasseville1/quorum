import { Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import ProtectedRoute from "./components/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
import AllFeedPage from "./pages/AllFeedPage";
import ReadingListPage from "./pages/ReadingListPage";
import FeedPage from "./pages/FeedPage";
import LabPage from "./pages/LabPage";
import SettingsPage from "./pages/SettingsPage";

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
        <Route path="/reading-list" element={<ReadingListPage />} />
        <Route path="/feeds/:feedId" element={<FeedPage />} />
        <Route path="/labs/:labId" element={<LabPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
    </Routes>
  );
}
