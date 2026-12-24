import { FormEvent, useState } from "react";
import { api } from "../api";
import { LectioLogo } from "./Icons";

interface LoginGateProps {
  onAuthenticated: () => void;
}

export function LoginGate({ onAuthenticated }: LoginGateProps) {
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!password) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.login(password);
      onAuthenticated();
    } catch {
      setError("Incorrect access password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-screen">
      <div className="panel login-card">
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16 }}>
          <LectioLogo size={28} />
          <div>
            <div style={{ fontWeight: 600, fontSize: 16, letterSpacing: "-0.02em" }}>Lectio</div>
            <div className="row-meta" style={{ marginTop: 0 }}>
              Personal Academic Workspace
            </div>
          </div>
        </div>

        {error && <div className="alert-bar">{error}</div>}

        <form onSubmit={(e) => void handleSubmit(e)} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <label>
            <div className="telemetry-label" style={{ marginBottom: 5 }}>Access Password</div>
            <input
              className="input"
              type="password"
              autoFocus
              placeholder="Enter Lectio password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          <button className="btn btn-primary" type="submit" disabled={submitting || !password}>
            {submitting ? "Unlocking…" : "Unlock Workspace"}
          </button>
        </form>
      </div>
    </div>
  );
}
