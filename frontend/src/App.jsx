import { useEffect } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Dashboard from "./pages/Dashboard";
import Launch from "./pages/Launch";
import Platforms from "./pages/Platforms";
import AddPlatform from "./pages/AddPlatform";
import Reports from "./pages/Reports";
import Report from "./pages/Report";
import Welcome from "./pages/Welcome";
import Chatbot from "./pages/Chatbot";
import Profile from "./pages/Profile";
import PublicBadge from "./pages/PublicBadge";
import PublicReport from "./pages/PublicReport";
import Team from "./pages/Team";
import AcceptInvite from "./pages/AcceptInvite";
import CGU from "./pages/legal/CGU";
import Confidentialite from "./pages/legal/Confidentialite";
import SessionGuard from "./components/SessionGuard";
import { getToken, isIdleExpired, logoutDueToInactivity } from "./api/client";

function PrivateRoute({ children }) {
  const token = getToken();
  const idle = Boolean(token && isIdleExpired());

  useEffect(() => {
    if (idle) logoutDueToInactivity();
  }, [idle]);

  if (!token) {
    return <Navigate to="/login" replace />;
  }
  if (idle) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-on-surface-variant">
        Session expirée, redirection...
      </div>
    );
  }
  return <SessionGuard>{children}</SessionGuard>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<Signup />} />
      <Route path="/cgu" element={<CGU />} />
      <Route path="/confidentialite" element={<Confidentialite />} />
      <Route path="/public/reports/:token" element={<PublicReport />} />
      <Route path="/public/badge/:token" element={<PublicBadge />} />
      <Route
        path="/welcome"
        element={
          <PrivateRoute>
            <Welcome />
          </PrivateRoute>
        }
      />
      <Route
        path="/dashboard"
        element={
          <PrivateRoute>
            <Dashboard />
          </PrivateRoute>
        }
      />
      <Route
        path="/launch"
        element={
          <PrivateRoute>
            <Launch />
          </PrivateRoute>
        }
      />
      <Route
        path="/platforms"
        element={
          <PrivateRoute>
            <Platforms />
          </PrivateRoute>
        }
      />
      <Route
        path="/platforms/new"
        element={
          <PrivateRoute>
            <AddPlatform />
          </PrivateRoute>
        }
      />
      <Route
        path="/reports"
        element={
          <PrivateRoute>
            <Reports />
          </PrivateRoute>
        }
      />
      <Route
        path="/reports/:auditId"
        element={
          <PrivateRoute>
            <Report />
          </PrivateRoute>
        }
      />
      <Route
        path="/reports/:auditId/chat"
        element={
          <PrivateRoute>
            <Chatbot />
          </PrivateRoute>
        }
      />
      <Route path="/invites/:token" element={<AcceptInvite />} />
      <Route
        path="/team"
        element={
          <PrivateRoute>
            <Team />
          </PrivateRoute>
        }
      />
      <Route
        path="/profile"
        element={
          <PrivateRoute>
            <Profile />
          </PrivateRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
