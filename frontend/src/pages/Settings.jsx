import { useNavigate } from "react-router-dom";
import { LogOut, ShieldCheck } from "lucide-react";
import toast from "react-hot-toast";
import { useAuth } from "../context/AuthContext";

export default function Settings() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    toast.success("Signed out successfully.");
    navigate("/login", { replace: true });
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h2 className="page-heading">Settings</h2>
          <p className="page-description">
            Manage your authenticated session and account details.
          </p>
        </div>
      </div>

      <div className="card section-card" style={{ maxWidth: 640 }}>
        <div className="section-header">
          <h3 className="section-title">Account Profile</h3>
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
              fontSize: 12,
              color: "var(--color-success)",
              fontWeight: 500
            }}
          >
            <ShieldCheck size={15} />
            Authenticated
          </span>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div>
            <div className="stat-label" style={{ marginBottom: 2 }}>
              Email Address
            </div>
            <div style={{ fontWeight: 500 }}>{user?.email || "—"}</div>
          </div>

          <div>
            <div className="stat-label" style={{ marginBottom: 2 }}>
              User ID
            </div>
            <code style={{ fontSize: 12, color: "var(--color-text-secondary)" }}>
              {user?.id || "—"}
            </code>
          </div>

          <div style={{ paddingTop: 12, borderTop: "1px solid var(--color-border)" }}>
            <button
              type="button"
              className="btn btn-danger-outline"
              onClick={handleLogout}
            >
              <LogOut size={16} />
              <span>Sign out of this device</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
