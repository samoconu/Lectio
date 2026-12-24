import type { Material, MaterialInsight } from "../api";
import { formatRelativeTime } from "../utils/academic";
import { IconRefresh } from "./Icons";
import { MarkdownMath } from "./MarkdownMath";

interface InsightDrawerProps {
  material: Material;
  insight: MaterialInsight | null;
  loading: boolean;
  error: string | null;
  studyActionBusy?: string | null;
  studyActionNote?: string | null;
  onClose: () => void;
  onReanalyze: () => void;
  onGenerateFlashcards?: () => void;
  onGeneratePracticeSheet?: () => void;
}

export function InsightDrawer({
  material,
  insight,
  loading,
  error,
  studyActionBusy,
  studyActionNote,
  onClose,
  onReanalyze,
  onGenerateFlashcards,
  onGeneratePracticeSheet,
}: InsightDrawerProps) {
  return (
    <div className="drawer-overlay" onClick={onClose} role="dialog" aria-modal="true">
      <div className="insight-drawer" onClick={(e) => e.stopPropagation()}>
        <div className="insight-drawer-head">
          <div style={{ minWidth: 0 }}>
            <div className="mission-kicker" style={{ marginBottom: 2 }}>
              {insight ? insight.doc_type_classified : material.doc_type} · {material.section_name || "General"}
            </div>
            <h2 className="insight-title">{material.filename}</h2>
          </div>
          <div style={{ display: "flex", gap: 8, flexShrink: 0 }}>
            {insight && (
              <button className="btn btn-sm" onClick={onReanalyze} disabled={loading}>
                <IconRefresh size={13} className={loading ? "spin" : undefined} />
                <span>Re-analyze</span>
              </button>
            )}
            <button className="btn btn-sm" onClick={onClose}>
              Close
            </button>
          </div>
        </div>

        <div className="insight-drawer-body">
          {loading && (
            <div className="empty-state">
              Analyzing document with Gemini… downloading file, extracting pages, and checking for deadlines.
            </div>
          )}

          {error && <div className="alert-bar">{error}</div>}

          {!loading && insight && (
            <>
              <div className="insight-meta-bar tabular">
                <span>Model: {insight.model_name}</span>
                <span>·</span>
                <span>{insight.was_cached ? "Cached (0 tokens)" : "Freshly analyzed"}</span>
                <span>·</span>
                <span>Updated {formatRelativeTime(insight.updated_at)}</span>
                {insight.extracted_deadlines_count > 0 && (
                  <>
                    <span>·</span>
                    <span style={{ color: "var(--signal-amber)", fontWeight: 600 }}>
                      {insight.extracted_deadlines_count} deadline(s) sent to Confirmation Inbox
                    </span>
                  </>
                )}
              </div>

              {(onGenerateFlashcards || onGeneratePracticeSheet) && (
                <div className="drawer-action-strip">
                  {onGenerateFlashcards && (
                    <button
                      className="btn btn-sm"
                      disabled={Boolean(studyActionBusy)}
                      onClick={onGenerateFlashcards}
                    >
                      {studyActionBusy === "flashcards" ? "Generating cards…" : "+ Generate Flashcards"}
                    </button>
                  )}
                  {onGeneratePracticeSheet && (
                    <button
                      className="btn btn-sm btn-primary"
                      disabled={Boolean(studyActionBusy)}
                      onClick={onGeneratePracticeSheet}
                    >
                      {studyActionBusy === "practice" ? "Building sheet…" : "+ Generate Practice Sheet"}
                    </button>
                  )}
                  {studyActionNote && <span className="row-meta">{studyActionNote}</span>}
                </div>
              )}

              {insight.key_topics.length > 0 && (
                <div className="topic-list">
                  {insight.key_topics.map((t) => (
                    <span key={t} className="topic-chip">
                      {t}
                    </span>
                  ))}
                </div>
              )}

              <MarkdownMath content={insight.summary_markdown} />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
