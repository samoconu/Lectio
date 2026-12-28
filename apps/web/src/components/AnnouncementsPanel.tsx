import { useState } from "react";
import type { Announcement, AnnouncementScanResponse } from "../api";
import { formatRelativeTime, formatShortCode, getCourseColor } from "../utils/academic";
import { IconArrowUpRight } from "./Icons";

interface AnnouncementsPanelProps {
  announcements: Announcement[];
  limit?: number;
  onScanDates?: () => Promise<AnnouncementScanResponse>;
}

export function AnnouncementsPanel({
  announcements,
  limit = 8,
  onScanDates,
}: AnnouncementsPanelProps) {
  const [scanning, setScanning] = useState(false);
  const [scanNote, setScanNote] = useState<string | null>(null);

  const shown = announcements.slice(0, limit);
  const unscannedCount = announcements.filter((a) => !a.is_scanned).length;

  async function handleScan() {
    if (!onScanDates || scanning) return;
    setScanning(true);
    setScanNote(null);
    try {
      const res = await onScanDates();
      if (res.scanned_count === 0) {
        setScanNote("All recent announcements are already scanned.");
      } else if (res.deadlines_found === 0) {
        setScanNote(`Scanned ${res.scanned_count} announcement(s) · no explicit dates found.`);
      } else {
        setScanNote(
          `Scanned ${res.scanned_count} announcement(s) · ${res.deadlines_found} date(s) sent to Confirmation Inbox.`
        );
      }
    } catch (err) {
      setScanNote(err instanceof Error ? err.message : "Announcement scan failed");
    } finally {
      setScanning(false);
    }
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <h3 className="panel-title">
          <span>Recent Announcements</span>
          <span className="panel-count tabular">{announcements.length}</span>
        </h3>
        {onScanDates && announcements.length > 0 && (
          <button
            className="btn btn-sm"
            disabled={scanning || unscannedCount === 0}
            onClick={() => void handleScan()}
            title="Scan unscanned announcements for midterm/assignment dates and send them to your Confirmation Inbox"
          >
            {scanning
              ? "Scanning…"
              : unscannedCount > 0
                ? `Scan for Dates (${unscannedCount})`
                : "Dates Scanned"}
          </button>
        )}
      </div>

      {scanNote && <div className="batch-status-line tabular">{scanNote}</div>}

      {shown.length === 0 ? (
        <div className="empty-state">No announcements synced yet.</div>
      ) : (
        <div className="row-list">
          {shown.map((a) => {
            const code = formatShortCode(a.course_shortname);
            const color = getCourseColor(a.course_shortname);
            const excerpt =
              a.body_text.length > 180 ? `${a.body_text.slice(0, 177)}…` : a.body_text;
            return (
              <div key={a.id} className="row-item">
                <div className="row-main">
                  <div className="row-heading">
                    {code && (
                      <span className="code-label" style={{ backgroundColor: color.soft, color: color.hex }}>
                        <span className="code-dot" style={{ backgroundColor: color.hex }} />
                        {code}
                      </span>
                    )}
                    <span className="row-title">{a.title}</span>
                  </div>
                  <div className="row-meta tabular">
                    {a.author ? `${a.author} · ` : ""}
                    {formatRelativeTime(a.posted_at)}
                  </div>
                  {excerpt && <div className="row-excerpt">{excerpt}</div>}
                  {a.source_url && (
                    <div style={{ marginTop: 6 }}>
                      <a
                        className="ext-link"
                        href={a.source_url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <span>Open in Moodle</span>
                        <IconArrowUpRight size={12} />
                      </a>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
