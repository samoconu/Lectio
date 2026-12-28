import { FormEvent, useEffect, useState } from "react";
import { api, NotificationLog } from "../api";
import { formatRelativeTime } from "../utils/academic";

export function ProfileView() {
  // Student Profile state
  const [fullName, setFullName] = useState("");
  const [studentId, setStudentId] = useState("");
  const [concordiaEmail, setConcordiaEmail] = useState("");
  const [program, setProgram] = useState("");
  const [advisorName, setAdvisorName] = useState("");
  const [advisorEmail, setAdvisorEmail] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);

  // Notification Settings state
  const [webhookUrl, setWebhookUrl] = useState("");
  const [publicUrl, setPublicUrl] = useState("https://lectio.myjumplog.com");
  const [notifyNewAssignments, setNotifyNewAssignments] = useState(true);
  const [notifyNewAnnouncements, setNotifyNewAnnouncements] = useState(true);
  const [notifyDeadline24h, setNotifyDeadline24h] = useState(true);
  const [notifyMorningBrief, setNotifyMorningBrief] = useState(false);
  const [autoScanAnnouncements, setAutoScanAnnouncements] = useState(true);
  const [morningBriefHour, setMorningBriefHour] = useState(8);
  const [quietStart, setQuietStart] = useState(23);
  const [quietEnd, setQuietEnd] = useState(7);
  const [timezone, setTimezone] = useState("America/Toronto");
  const [notifSaving, setNotifSaving] = useState(false);
  const [notifSaved, setNotifSaved] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testNote, setTestNote] = useState<string | null>(null);
  const [logs, setLogs] = useState<NotificationLog[]>([]);

  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const [p, n, l] = await Promise.all([
          api.getProfile(),
          api.getNotificationSettings(),
          api.listNotificationLogs(),
        ]);
        setFullName(p.full_name || "");
        setStudentId(p.student_id || "");
        setConcordiaEmail(p.concordia_email || "");
        setProgram(p.program || "");
        setAdvisorName(p.advisor_name || "");
        setAdvisorEmail(p.advisor_email || "");

        setWebhookUrl(n.discord_webhook_url || "");
        setPublicUrl(n.app_public_url || "https://lectio.myjumplog.com");
        setNotifyNewAssignments(n.notify_new_assignments);
        setNotifyNewAnnouncements(n.notify_new_announcements);
        setNotifyDeadline24h(n.notify_deadline_24h);
        setNotifyMorningBrief(n.notify_morning_brief);
        setAutoScanAnnouncements(n.auto_scan_announcements);
        setMorningBriefHour(n.morning_brief_hour);
        setQuietStart(n.quiet_start_hour);
        setQuietEnd(n.quiet_end_hour);
        setTimezone(n.timezone || "America/Toronto");
        setLogs(l);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load settings");
      }
    })();
  }, []);

  async function handleSaveProfile(e: FormEvent) {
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

  async function handleSaveNotifications(e: FormEvent) {
    e.preventDefault();
    setNotifSaving(true);
    setError(null);
    setNotifSaved(false);
    try {
      await api.saveNotificationSettings({
        discord_webhook_url: webhookUrl.trim() || null,
        app_public_url: publicUrl.trim() || "https://lectio.myjumplog.com",
        notify_new_assignments: notifyNewAssignments,
        notify_new_announcements: notifyNewAnnouncements,
        notify_deadline_24h: notifyDeadline24h,
        notify_morning_brief: notifyMorningBrief,
        auto_scan_announcements: autoScanAnnouncements,
        morning_brief_hour: morningBriefHour,
        quiet_start_hour: quietStart,
        quiet_end_hour: quietEnd,
        timezone,
      });
      setNotifSaved(true);
      setTimeout(() => setNotifSaved(false), 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save notification settings");
    } finally {
      setNotifSaving(false);
    }
  }

  async function handleSendTest() {
    setTesting(true);
    setTestNote(null);
    setError(null);
    try {
      await api.sendTestNotification();
      setTestNote("Test alert sent! Check Discord on your phone.");
      const latestLogs = await api.listNotificationLogs();
      setLogs(latestLogs);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Test notification failed");
    } finally {
      setTesting(false);
    }
  }

  return (
    <div className="workspace-col" style={{ maxWidth: 720 }}>
      {error && <div className="alert-bar">{error}</div>}

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Student Profile</h2>
        </div>

        <form className="panel-body" onSubmit={(e) => void handleSaveProfile(e)}>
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

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Proactive Notifications (Discord Webhook)</h2>
        </div>

        <form className="panel-body" onSubmit={(e) => void handleSaveNotifications(e)}>
          <p className="row-meta" style={{ marginTop: 0, marginBottom: 16 }}>
            Receive deduplicated phone &amp; desktop alerts for new assignments, announcements, and 24-hour deadlines.
            Ordinary lecture slides are ignored so you never get spammed.
          </p>

          <label style={{ display: "block", marginBottom: 14 }}>
            <div className="telemetry-label" style={{ marginBottom: 5 }}>Discord Webhook URL</div>
            <input
              className="input mono"
              type="password"
              placeholder="https://discord.com/api/webhooks/..."
              value={webhookUrl}
              onChange={(e) => setWebhookUrl(e.target.value)}
            />
          </label>

          <div style={{ display: "flex", flexDirection: "column", gap: 10, marginBottom: 16 }}>
            <label style={{ display: "flex", alignItems: "center", gap: 10, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={notifyNewAssignments}
                onChange={(e) => setNotifyNewAssignments(e.target.checked)}
              />
              <span>New assignments posted on Moodle</span>
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: 10, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={notifyNewAnnouncements}
                onChange={(e) => setNotifyNewAnnouncements(e.target.checked)}
              />
              <span>New course announcements</span>
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: 10, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={autoScanAnnouncements}
                onChange={(e) => setAutoScanAnnouncements(e.target.checked)}
              />
              <span>Auto-scan newly arrived announcements for exam &amp; deadline dates</span>
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: 10, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={notifyDeadline24h}
                onChange={(e) => setNotifyDeadline24h(e.target.checked)}
              />
              <span>24-hour deadline reminders (confirmed, unmuted deadlines)</span>
            </label>
            <label style={{ display: "flex", alignItems: "center", gap: 10, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={notifyMorningBrief}
                onChange={(e) => setNotifyMorningBrief(e.target.checked)}
              />
              <span>Morning Focus ping at {morningBriefHour}:00 (silent on clear days, no flashcards)</span>
            </label>
          </div>

          <div className="form-grid-2" style={{ marginBottom: 16 }}>
            <label>
              <div className="telemetry-label" style={{ marginBottom: 5 }}>Quiet Hours Start (24h)</div>
              <input
                className="input mono"
                type="number"
                min={0}
                max={23}
                value={quietStart}
                onChange={(e) => setQuietStart(Number(e.target.value))}
              />
            </label>
            <label>
              <div className="telemetry-label" style={{ marginBottom: 5 }}>Quiet Hours End (24h)</div>
              <input
                className="input mono"
                type="number"
                min={0}
                max={23}
                value={quietEnd}
                onChange={(e) => setQuietEnd(Number(e.target.value))}
              />
            </label>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            <button className="btn btn-primary" type="submit" disabled={notifSaving}>
              {notifSaving ? "Saving…" : "Save Notification Settings"}
            </button>
            <button
              className="btn"
              type="button"
              disabled={testing || !webhookUrl.trim()}
              onClick={() => void handleSendTest()}
            >
              {testing ? "Sending…" : "Send Test Alert"}
            </button>
            {notifSaved && <span className="row-meta" style={{ color: "var(--signal-green)" }}>Saved</span>}
            {testNote && <span className="row-meta" style={{ color: "var(--signal-green)" }}>{testNote}</span>}
          </div>
        </form>

        {logs.length > 0 && (
          <div style={{ borderTop: "1px solid var(--border-subtle)" }}>
            <div className="section-group-label">Recent Delivery Log ({logs.length})</div>
            <div className="row-list">
              {logs.slice(0, 6).map((l) => (
                <div key={l.id} className="row-item">
                  <div className="row-main">
                    <div className="row-title">{l.title}</div>
                    <div className="row-meta tabular">
                      {l.channel} · {formatRelativeTime(l.sent_at)}
                      {l.error_message ? ` · ${l.error_message}` : ""}
                    </div>
                  </div>
                  <div className="row-right">
                    <span className="doc-tag">{l.status}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
