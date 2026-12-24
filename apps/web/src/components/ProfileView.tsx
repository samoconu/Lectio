import { FormEvent, useEffect, useState } from "react";
import { api } from "../api";

export function ProfileView() {
  const [fullName, setFullName] = useState("");
  const [studentId, setStudentId] = useState("");
  const [concordiaEmail, setConcordiaEmail] = useState("");
  const [program, setProgram] = useState("");
  const [advisorName, setAdvisorName] = useState("");
  const [advisorEmail, setAdvisorEmail] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const p = await api.getProfile();
        setFullName(p.full_name || "");
        setStudentId(p.student_id || "");
        setConcordiaEmail(p.concordia_email || "");
        setProgram(p.program || "");
        setAdvisorName(p.advisor_name || "");
        setAdvisorEmail(p.advisor_email || "");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load profile");
      }
    })();
  }, []);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSavedNotice(false);
    try {
      await api.saveProfile({
        full_name: fullName.trim() || null,
        student_id: studentId.trim() || null,
        concordia_email: concordiaEmail.trim() || null,
        program: program.trim() || null,
        advisor_name: advisorName.trim() || null,
        advisor_email: advisorEmail.trim() || null,
      });
      setSavedNotice(true);
      setTimeout(() => setSavedNotice(false), 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save profile");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div style={{ maxWidth: 680 }}>
      {error && <div className="alert-bar">{error}</div>}

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Student Profile</h2>
        </div>

        <form className="panel-body" onSubmit={(e) => void handleSubmit(e)}>
          <p className="row-meta" style={{ marginTop: 0, marginBottom: 18 }}>
            Stored in your own PostgreSQL database. Lectio uses these details automatically when drafting emails to
            professors or your Concordia academic advisor.
          </p>

          <div className="form-grid-2" style={{ marginBottom: 14 }}>
            <label>
              <div className="telemetry-label" style={{ marginBottom: 5 }}>Full Name</div>
              <input
                className="input"
                placeholder="e.g. Alex Tremblay"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </label>
            <label>
              <div className="telemetry-label" style={{ marginBottom: 5 }}>Concordia Student ID</div>
              <input
                className="input mono"
                placeholder="e.g. 40123456"
                value={studentId}
                onChange={(e) => setStudentId(e.target.value)}
              />
            </label>
          </div>

          <div className="form-grid-2" style={{ marginBottom: 14 }}>
            <label>
              <div className="telemetry-label" style={{ marginBottom: 5 }}>Concordia Email</div>
              <input
                className="input"
                type="email"
                placeholder="netname@live.concordia.ca"
                value={concordiaEmail}
                onChange={(e) => setConcordiaEmail(e.target.value)}
              />
            </label>
            <label>
              <div className="telemetry-label" style={{ marginBottom: 5 }}>Program / Major</div>
              <input
                className="input"
                placeholder="e.g. BEng Software Engineering"
                value={program}
                onChange={(e) => setProgram(e.target.value)}
              />
            </label>
          </div>

          <div
            className="form-grid-2"
            style={{
              borderTop: "1px solid var(--border-subtle)",
              paddingTop: 16,
              marginTop: 16,
              marginBottom: 16,
            }}
          >
            <label>
              <div className="telemetry-label" style={{ marginBottom: 5 }}>Academic Advisor Name</div>
              <input
                className="input"
                placeholder="Optional"
                value={advisorName}
                onChange={(e) => setAdvisorName(e.target.value)}
              />
            </label>
            <label>
              <div className="telemetry-label" style={{ marginBottom: 5 }}>Academic Advisor Email</div>
              <input
                className="input"
                type="email"
                placeholder="advisor@concordia.ca"
                value={advisorEmail}
                onChange={(e) => setAdvisorEmail(e.target.value)}
              />
            </label>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <button className="btn btn-primary" type="submit" disabled={saving}>
              {saving ? "Saving…" : "Save Profile"}
            </button>
            {savedNotice && <span className="row-meta" style={{ color: "var(--signal-green)" }}>Profile saved</span>}
          </div>
        </form>
      </section>
    </div>
  );
}
