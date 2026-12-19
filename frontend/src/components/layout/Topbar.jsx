import { Menu, ChevronRight } from "lucide-react";
import { useAuth } from "../../context/AuthContext";

export default function Topbar({ title, breadcrumbs = [], onMenuClick }) {
  const { user } = useAuth();
  const initial = user?.email ? user.email.charAt(0).toUpperCase() : "U";

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={onMenuClick}
          aria-label="Open navigation menu"
        >
          <Menu size={18} />
        </button>

        <div>
          {breadcrumbs.length > 0 && (
            <div className="breadcrumbs" aria-label="Breadcrumb">
              {breadcrumbs.map((crumb, idx) => (
                <span
                  key={crumb}
                  style={{ display: "inline-flex", alignItems: "center", gap: 6 }}
                >
                  {idx > 0 && <ChevronRight size={12} />}
                  <span>{crumb}</span>
                </span>
              ))}
            </div>
          )}
          <h1 className="topbar-title">{title}</h1>
        </div>
      </div>

      <div className="topbar-right">
        <div className="topbar-user-pill">
          <span className="user-avatar" style={{ width: 26, height: 26, fontSize: 12 }}>
            {initial}
          </span>
          <span className="topbar-user-email">{user?.email}</span>
        </div>
      </div>
    </header>
  );
}
