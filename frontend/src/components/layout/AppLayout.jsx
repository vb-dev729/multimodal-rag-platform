import { useState } from "react";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import toast from "react-hot-toast";
import { useAuth } from "../../context/AuthContext";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";

const ROUTE_META = {
  "/dashboard": { title: "Dashboard", breadcrumbs: ["Workspace", "Dashboard"] },
  "/documents": { title: "My Documents", breadcrumbs: ["Workspace", "My Documents"] },
  "/chat": { title: "ContextIQ Assistant", breadcrumbs: ["Workspace", "ContextIQ Assistant"] },
  "/history": { title: "Chat History", breadcrumbs: ["Workspace", "Chat History"] },
  "/settings": { title: "Settings", breadcrumbs: ["Workspace", "Settings"] }
};

export default function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { logout } = useAuth();

  const meta = ROUTE_META[pathname] || {
    title: "ContextIQ",
    breadcrumbs: ["Workspace"]
  };

  const handleLogout = () => {
    logout();
    toast.success("Signed out successfully.");
    navigate("/login", { replace: true });
  };

  return (
    <div className="app-shell">
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        onLogout={handleLogout}
      />
      <div className="app-main">
        <Topbar
          title={meta.title}
          breadcrumbs={meta.breadcrumbs}
          onMenuClick={() => setSidebarOpen(true)}
        />
        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
