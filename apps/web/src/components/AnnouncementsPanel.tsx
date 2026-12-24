import type { Announcement } from "../api";
import { formatRelativeTime, formatShortCode, getCourseColor } from "../utils/academic";
import { IconArrowUpRight } from "./Icons";

interface AnnouncementsPanelProps {
  announcements: Announcement[];
  limit?: number;
}

export function AnnouncementsPanel({ announcements, limit = 8 }: AnnouncementsPanelProps) {
  const shown = announcements.slice(0, limit);

  return (
    <section className="panel">
      <div className="panel-header">
        <h3 className="panel-title">
          <span>Recent Announcements</span>
          <span className="panel-count tabular">{announcements.length}</span>
        </h3>
      </div>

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
