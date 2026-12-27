import { useEffect, useState } from "react";
import { api, API_BASE } from "../api";
import { IconArrowUpRight, IconCalendar } from "./Icons";

interface CalendarSyncModalProps {
  onClose: () => void;
}

export function CalendarSyncModal({ onClose }: CalendarSyncModalProps) {
  const [feedUrl, setFeedUrl] = useState<string>("");
  const [hasToken, setHasToken] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const sub = await api.getCalendarSubscription();
        const origin = API_BASE || window.location.origin;
        const full = sub.token
          ? `${origin}${sub.feed_path}?token=${encodeURIComponent(sub.token)}`
          : `${origin}${sub.feed_path}`;
        setFeedUrl(full);
        setHasToken(sub.has_token);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load calendar feed URL");
      }
    })();
  }, []);

  const googleSubscribeUrl = feedUrl
    ? `https://calendar.google.com/calendar/r?cid=${encodeURIComponent(feedUrl)}`
    : "";

  function handleCopy() {
    if (!feedUrl) return;
    void navigator.clipboard.writeText(feedUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="drawer-overlay" onClick={onClose} role="dialog" aria-modal="true">
      <div
        className="panel"
        style={{
          margin: "auto",
          width: "min(520px, calc(100vw - 32px))",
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

        <p className="row-meta" style={{ marginTop: 0, marginBottom: 14, lineHeight: 1.55 }}>
          Subscribe once to sync all confirmed, unmuted deadlines to Google Calendar (PC &amp; phone), Apple Calendar,
          or Outlook. Google Calendar refreshes subscribed feeds automatically every ~12–24 hours.
        </p>

        {feedUrl && (
          <>
            <div className="telemetry-label" style={{ marginBottom: 5 }}>
              {hasToken ? "Protected iCal Feed URL (keep private)" : "iCal Feed URL"}
            </div>
            <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
              <input className="input mono" readOnly value={feedUrl} style={{ fontSize: 12 }} />
              <button className="btn" onClick={handleCopy}>
                {copied ? "Copied" : "Copy"}
              </button>
            </div>

            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <a
                className="btn btn-primary"
                href={googleSubscribeUrl}
                target="_blank"
                rel="noreferrer"
              >
                <span>Open in Google Calendar</span>
                <IconArrowUpRight size={13} />
              </a>
            </div>

            <div className="row-meta" style={{ marginTop: 14 }}>
              Manual Google Calendar path: <strong>Other calendars (+) → From URL → paste link → Add calendar</strong>.
            </div>
          </>
        )}
      </div>
    </div>
  );
}
