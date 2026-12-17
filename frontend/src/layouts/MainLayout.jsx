import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const NAV = [
  { to: "/dashboard", label: "Dashboard", icon: "▦", roles: ["ADMIN", "MANAGER", "EMPLOYEE"] },
  { to: "/documents", label: "Documents", icon: "🗂", roles: ["ADMIN", "MANAGER", "EMPLOYEE"] },
  { to: "/documents/upload", label: "Upload", icon: "⬆", roles: ["ADMIN", "MANAGER"] },
  { to: "/documents/permissions", label: "Permissions", icon: "🔒", roles: ["ADMIN"] },
  { to: "/chat", label: "Ask DocuMind", icon: "💬", roles: ["ADMIN", "MANAGER", "EMPLOYEE"] },
  { to: "/conversations", label: "History", icon: "🕘", roles: ["ADMIN", "MANAGER", "EMPLOYEE"] },
  { to: "/team", label: "Team", icon: "👥", roles: ["ADMIN"] },
  { to: "/audit-logs", label: "Audit Logs", icon: "📋", roles: ["ADMIN"] },
  { to: "/profile", label: "Profile", icon: "⚙", roles: ["ADMIN", "MANAGER", "EMPLOYEE"] },
];

export default function MainLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="flex w-60 shrink-0 flex-col bg-slate-900 text-slate-200">
        <div className="flex items-center gap-2 px-5 py-5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-sm font-bold text-white">
            D
          </span>
          <div>
            <p className="text-sm font-semibold text-white">DocuMind</p>
            <p className="text-[11px] text-slate-400">{user?.organization_name}</p>
          </div>
        </div>
        <nav className="mt-2 flex-1 space-y-1 px-3">
          {NAV.filter((item) => item.roles.includes(user?.role)).map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm ${
                  isActive
                    ? "bg-indigo-600 text-white"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`
              }
            >
              <span className="w-4 text-center">{item.icon}</span>
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-slate-800 px-5 py-4">
          <p className="truncate text-sm font-medium text-white">{user?.full_name}</p>
          <p className="truncate text-xs text-slate-400">{user?.email}</p>
          <button
            onClick={handleLogout}
            className="mt-3 w-full rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
          >
            Log out
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-8 py-8">
        <Outlet />
      </main>
    </div>
  );
}
