import { useState } from "react";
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
  onBuildAssignmentPrompt?: (force?: boolean) => void;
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
  onBuildAssignmentPrompt,
}: InsightDrawerProps) {
  const [copiedPrompt, setCopiedPrompt] = useState(false);

  function handleCopyPrompt() {
    if (!insight?.assignment_prompt) return;
    void navigator.clipboard.writeText(insight.assignment_prompt);
    setCopiedPrompt(true);
    setTimeout(() => setCopiedPrompt(false), 2000);
  }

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

              {(onGenerateFlashcards || onGeneratePracticeSheet || onBuildAssignmentPrompt) && (
                <div className="drawer-action-strip">
                  {onBuildAssignmentPrompt && (
                    <button
                      className={`btn btn-sm ${insight.doc_type_classified === "assignment" ? "btn-primary" : ""}`}
                      disabled={Boolean(studyActionBusy)}
                      onClick={() => onBuildAssignmentPrompt(false)}
                    >
                      {studyActionBusy === "prompt"
                        ? "Building prompt…"
                        : insight.assignment_prompt
                          ? "Refresh Study Prompt"
                          : "+ Build Study Prompt"}
                    </button>
                  )}
                  {onGenerateFlashcards && (
                    <button
                      className="btn btn-sm"
                      disabled={Boolean(studyActionBusy)}
                      onClick={onGenerateFlashcards}
                    >
                      {studyActionBusy === "flashcards" ? "Generating cards…" : "+ Flashcards"}
                    </button>
                  )}
                  {onGeneratePracticeSheet && (
                    <button
                      className={`btn btn-sm ${insight.doc_type_classified !== "assignment" ? "btn-primary" : ""}`}
                      disabled={Boolean(studyActionBusy)}
                      onClick={onGeneratePracticeSheet}
                    >
                      {studyActionBusy === "practice" ? "Building sheet…" : "+ Practice Sheet"}
                    </button>
                  )}
                  {studyActionNote && <span className="row-meta">{studyActionNote}</span>}
                </div>
              )}

              {insight.assignment_prompt && (
                <div className="email-card" style={{ marginTop: 0, marginBottom: 18 }}>
                  <div className="email-card-head">
                    <span style={{ fontWeight: 600 }}>Reference Study Prompt (Copy to Reasoning Model)</span>
                    <div style={{ display: "flex", gap: 6 }}>
                      {onBuildAssignmentPrompt && (
                        <button
                          className="btn btn-sm"
                          disabled={Boolean(studyActionBusy)}
                          onClick={() => onBuildAssignmentPrompt(true)}
                        >
                          Regenerate
                        </button>
                      )}
                      <button className="btn btn-sm btn-primary" onClick={handleCopyPrompt}>
                        {copiedPrompt ? "Copied" : "Copy Prompt"}
                      </button>
                    </div>
                  </div>
                  <pre className="email-body-pre" style={{ maxHeight: 260, overflowY: "auto" }}>
                    {insight.assignment_prompt}
                  </pre>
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
