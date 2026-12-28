import type { TodaysFocus } from "../api";
import { formatShortCode, getCourseColor } from "../utils/academic";

interface TodaysFocusPanelProps {
  focus: TodaysFocus | null;
  onSelectCourse: (courseId: number) => void;
  onOpenDeadlines: () => void;
}

const CATEGORY_LABEL: Record<string, string> = {
  urgent_deadline: "DUE < 24H",
  upcoming_deadline: "DUE SOON",
  pending_confirmation: "CONFIRM",
  new_assignment: "NEW ASSIGN",
};

export function TodaysFocusPanel({
  focus,
  onSelectCourse,
  onOpenDeadlines,
}: TodaysFocusPanelProps) {
  if (!focus) return null;

  return (
    <section className="panel" style={{ marginBottom: "var(--space-6)" }}>
      <div className="panel-header">
        <h2 className="panel-title">
          <span>Today&apos;s Focus</span>
          <span className="panel-count tabular">{focus.items.length}</span>
        </h2>
        <span className="row-meta mono">{focus.date_label}</span>
      </div>

      {focus.items.length === 0 ? (
        <div className="empty-state" style={{ padding: "14px 18px" }}>
          Clear day — no deadlines within 72 hours, pending confirmations, or new assignments.
        </div>
      ) : (
        <div className="row-list">
          {focus.items.map((item, idx) => {
            const code = formatShortCode(item.course_shortname);
            const color = getCourseColor(item.course_shortname);
            const urgencyClass =
              item.category === "urgent_deadline"
                ? "urgency-urgent"
                : item.category === "pending_confirmation" || item.category === "upcoming_deadline"
                  ? "urgency-soon"
                  : "";
            return (
              <div
                key={`${item.category}-${idx}`}
                className={`row-item ${urgencyClass}`}
                style={{ cursor: "pointer" }}
                onClick={() => {
                  if (item.course_id) {
                    onSelectCourse(item.course_id);
                  } else {
                    onOpenDeadlines();
                  }
                }}
              >
                <div className="row-main">
                  <div className="row-heading">
                    {code && (
                      <span className="code-label" style={{ backgroundColor: color.soft, color: color.hex }}>
                        <span className="code-dot" style={{ backgroundColor: color.hex }} />
                        {code}
                      </span>
                    )}
                    <span className="row-title">{item.title}</span>
                  </div>
                  <div className="row-meta">{item.detail}</div>
                </div>
                <div className="row-right">
                  <span className="doc-tag">{CATEGORY_LABEL[item.category] || item.category}</span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
