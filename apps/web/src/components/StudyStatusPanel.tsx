import type { Deadline } from "../api";
import { formatShortCode, formatTimestamp, getCourseColor } from "../utils/academic";

interface StudyStatusPanelProps {
  flashcardsDueCount: number;
  pendingDeadlines: Deadline[];
  onOpenStudy: () => void;
  onConfirmDeadline: (id: number) => Promise<void>;
  onDismissDeadline: (id: number) => Promise<void>;
}

export function StudyStatusPanel({
  flashcardsDueCount,
  pendingDeadlines,
  onOpenStudy,
  onConfirmDeadline,
  onDismissDeadline,
}: StudyStatusPanelProps) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h3 className="panel-title">
          <span>Confirmation Inbox & Study</span>
          {pendingDeadlines.length > 0 && (
            <span className="panel-count tabular">{pendingDeadlines.length}</span>
          )}
        </h3>
      </div>

      <div className="study-row">
        <span className="study-label">Flashcards due today</span>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span className="study-val tabular">{flashcardsDueCount}</span>
          <button className="btn btn-sm" onClick={onOpenStudy}>
            Open Study
          </button>
        </div>
      </div>
      <div className="study-row">
        <span className="study-label">AI-extracted dates awaiting review</span>
        <span className="study-val tabular">{pendingDeadlines.length}</span>
      </div>

      {pendingDeadlines.length > 0 && (
        <div className="row-list">
          {pendingDeadlines.map((d) => {
            const code = formatShortCode(d.course_shortname);
            const color = getCourseColor(d.course_shortname);
            return (
              <div key={d.id} className="row-item urgency-soon">
                <div className="row-main">
                  <div className="row-heading">
                    {code && (
                      <span className="code-label" style={{ backgroundColor: color.soft, color: color.hex }}>
                        <span className="code-dot" style={{ backgroundColor: color.hex }} />
                        {code}
                      </span>
                    )}
                    <span className="row-title">{d.title}</span>
                  </div>
                  <div className="row-meta tabular">
                    Proposed {formatTimestamp(d.due_at)}
                    {d.source_citation ? ` · ${d.source_citation}` : ""}
                    {typeof d.confidence === "number" ? ` · ${Math.round(d.confidence * 100)}%` : ""}
                  </div>
                  {d.description && <div className="row-excerpt">{d.description}</div>}
                </div>
                <div className="row-right">
                  <button className="btn btn-sm btn-primary" onClick={() => void onConfirmDeadline(d.id)}>
                    Confirm
                  </button>
                  <button className="btn btn-ghost" onClick={() => void onDismissDeadline(d.id)}>
                    Dismiss
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
