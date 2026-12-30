import { useEffect, useState } from "react";
import { api, API_BASE } from "../api";
import { IconArrowUpRight, IconCalendar } from "./Icons";

interface CalendarSyncModalProps {
  onClose: () => void;
}

export function CalendarSyncModal({ onClose }: CalendarSyncModalProps) {
  const [deadlinesUrl, setDeadlinesUrl] = useState<string>("");
  const [classesUrl, setClassesUrl] = useState<string>("");
  const [hasToken, setHasToken] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const sub = await api.getCalendarSubscription();
        const origin = API_BASE || window.location.origin;
        const suffix = sub.token ? `?token=${encodeURIComponent(sub.token)}` : "";
        setDeadlinesUrl(`${origin}${sub.feed_path}${suffix}`);
        setClassesUrl(`${origin}${sub.classes_feed_path}${suffix}`);
        setHasToken(sub.has_token);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load calendar feed URLs");
      }
    })();
  }, []);

  function handleCopy(key: string, url: string) {
    if (!url) return;
    void navigator.clipboard.writeText(url);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  }

  return (
    <div className="drawer-overlay" onClick={onClose} role="dialog" aria-modal="true">
      <div
        className="panel"
        style={{
          margin: "auto",
          width: "min(560px, calc(100vw - 32px))",
          padding: 22,
          boxShadow: "0 16px 40px rgba(0, 0, 0, 0.16)",
        }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <IconCalendar size={16} />
            <h2 className="insight-title" style={{ margin: 0 }}>
              Sync to Google Calendar
            </h2>
          </div>
          <button className="btn btn-sm" onClick={onClose}>
            Close
          </button>
        </div>

        {error && <div className="alert-bar">{error}</div>}

        <p className="row-meta" style={{ marginTop: 0, marginBottom: 16, lineHeight: 1.55 }}>
          Subscribe to both calendars separately so you can assign <strong>different colors</strong> to your{" "}
          <strong>Class Schedule</strong> and your <strong>Academic Deadlines</strong> in Google Calendar.
        </p>

        {classesUrl && (
          <div style={{ marginBottom: 18, paddingBottom: 16, borderBottom: "1px solid var(--border-subtle)" }}>
            <div className="telemetry-label" style={{ marginBottom: 6 }}>
              1. Weekly Class Schedule {hasToken ? "(Protected)" : ""}
            </div>
            <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
              <input className="input mono" readOnly value={classesUrl} style={{ fontSize: 12 }} />
              <button className="btn" onClick={() => handleCopy("classes", classesUrl)}>
                {copiedKey === "classes" ? "Copied" : "Copy"}
              </button>
            </div>
            <a
              className="btn btn-primary btn-sm"
              href={`https://calendar.google.com/calendar/r?cid=${encodeURIComponent(classesUrl)}`}
              target="_blank"
              rel="noreferrer"
            >
              <span>Add Class Schedule to Google Calendar</span>
              <IconArrowUpRight size={13} />
            </a>
          </div>
        )}

        {deadlinesUrl && (
          <div>
            <div className="telemetry-label" style={{ marginBottom: 6 }}>
              2. Academic Deadlines &amp; Exams {hasToken ? "(Protected)" : ""}
            </div>
            <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
              <input className="input mono" readOnly value={deadlinesUrl} style={{ fontSize: 12 }} />
              <button className="btn" onClick={() => handleCopy("deadlines", deadlinesUrl)}>
                {copiedKey === "deadlines" ? "Copied" : "Copy"}
              </button>
            </div>
            <a
              className="btn btn-sm"
              href={`https://calendar.google.com/calendar/r?cid=${encodeURIComponent(deadlinesUrl)}`}
              target="_blank"
              rel="noreferrer"
            >
              <span>Add Deadlines to Google Calendar</span>
              <IconArrowUpRight size={13} />
            </a>
          </div>
        )}
      </div>
    </div>
  );
}
