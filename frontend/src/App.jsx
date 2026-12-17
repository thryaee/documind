import { Navigate, Route, Routes } from "react-router-dom";
import MainLayout from "./layouts/MainLayout.jsx";
import ProtectedRoute from "./components/ProtectedRoute.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import RegisterPage from "./pages/RegisterPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import DocumentsPage from "./pages/DocumentsPage.jsx";
import UploadDocumentPage from "./pages/UploadDocumentPage.jsx";
import DocumentPermissionsPage from "./pages/DocumentPermissionsPage.jsx";
import ChatPage from "./pages/ChatPage.jsx";
import ConversationsPage from "./pages/ConversationsPage.jsx";
import TeamPage from "./pages/TeamPage.jsx";
import AuditLogsPage from "./pages/AuditLogsPage.jsx";
import ProfilePage from "./pages/ProfilePage.jsx";

function withLayout(roles) {
  return (
    <ProtectedRoute roles={roles}>
      <MainLayout />
    </ProtectedRoute>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/dashboard" element={withLayout()}>
        <Route index element={<DashboardPage />} />
      </Route>
      <Route path="/documents" element={withLayout()}>
        <Route index element={<DocumentsPage />} />
        <Route path="upload" element={<UploadDocumentPage />} />
        <Route path="permissions" element={<DocumentPermissionsPage />} />
      </Route>
      <Route path="/chat" element={withLayout()}>
        <Route index element={<ChatPage />} />
      </Route>
      <Route path="/conversations" element={withLayout()}>
        <Route index element={<ConversationsPage />} />
      </Route>
      <Route path="/team" element={withLayout(["ADMIN"])}>
        <Route index element={<TeamPage />} />
      </Route>
      <Route path="/audit-logs" element={withLayout(["ADMIN"])}>
        <Route index element={<AuditLogsPage />} />
      </Route>
      <Route path="/profile" element={withLayout()}>
        <Route index element={<ProfilePage />} />
      </Route>
      <Route path="/" element={<Navigate to="/dashboard" replace />} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
