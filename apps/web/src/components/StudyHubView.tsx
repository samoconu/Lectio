import { useEffect, useState } from "react";
import { api, Course, Flashcard, PracticeSheet } from "../api";
import {
  formatRelativeTime,
  formatShortCode,
  getCourseColor,
  parseCourseMeta,
} from "../utils/academic";
import { MarkdownMath } from "./MarkdownMath";

interface StudyHubViewProps {
  courses: Course[];
  onQueueChanged: () => Promise<void>;
}

export function StudyHubView({ courses, onQueueChanged }: StudyHubViewProps) {
  const [tab, setTab] = useState<"flashcards" | "practice">("flashcards");
  const [courseFilter, setCourseFilter] = useState<string>("");
  const [dueCards, setDueCards] = useState<Flashcard[]>([]);
  const [allCards, setAllCards] = useState<Flashcard[]>([]);
  const [showAllCards, setShowAllCards] = useState(false);
  const [revealed, setRevealed] = useState(false);
  const [reviewing, setReviewing] = useState(false);

  const [sheets, setSheets] = useState<PracticeSheet[]>([]);
  const [activeSheetId, setActiveSheetId] = useState<number | null>(null);
  const [revealState, setRevealState] = useState<Record<number, number>>({});
  const [error, setError] = useState<string | null>(null);

  async function loadStudyData() {
    try {
      setError(null);
      const cid = courseFilter ? Number(courseFilter) : undefined;
      const [due, all, ps] = await Promise.all([
        api.listFlashcards({ courseId: cid, dueOnly: true }),
        api.listFlashcards({ courseId: cid, dueOnly: false }),
        api.listPracticeSheets(cid),
      ]);
      setDueCards(due);
      setAllCards(all);
      setSheets(ps);
      setRevealed(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load study items");
    }
  }

  useEffect(() => {
    void loadStudyData();
  }, [courseFilter]);

  const currentCard = dueCards[0] ?? null;

  async function handleRate(rating: "again" | "hard" | "good" | "easy") {
    if (!currentCard || reviewing) return;
    setReviewing(true);
    try {
      await api.reviewFlashcard(currentCard.id, rating);
      setRevealed(false);
      await loadStudyData();
      await onQueueChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review failed");
    } finally {
      setReviewing(false);
    }
  }

  async function handleDeleteCard(cardId: number) {
    try {
      setError(null);
      await api.deleteFlashcard(cardId);
      setRevealed(false);
      await loadStudyData();
      await onQueueChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete flashcard");
    }
  }

  async function handleDeleteCardSet(materialId: number) {
    try {
      setError(null);
      await api.deleteMaterialFlashcards(materialId);
      setRevealed(false);
      await loadStudyData();
      await onQueueChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete flashcard set");
    }
  }

  const cardSets = (() => {
    const map = new Map<
      string,
      { key: string; materialId: number | null; label: string; courseShortname: string | null; cards: Flashcard[] }
    >();
    for (const c of allCards) {
      const fileLabel = c.source_citation?.split("·")[0]?.trim() || "General Flashcards";
      const key = c.material_id !== null ? `mat-${c.material_id}` : `misc-${c.course_id}`;
      const existing = map.get(key);
      if (existing) {
        existing.cards.push(c);
      } else {
        map.set(key, {
          key,
          materialId: c.material_id,
          label: fileLabel,
          courseShortname: c.course_shortname,
          cards: [c],
        });
      }
    }
    return Array.from(map.values());
  })();

  // Keyboard shortcuts for fast Apple-grade FSRS review (Space = reveal, 1-4 = rate)
  useEffect(() => {
    if (tab !== "flashcards" || !currentCard) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.code === "Space" && !revealed) {
        e.preventDefault();
        setRevealed(true);
      } else if (revealed) {
        if (e.key === "1") void handleRate("again");
        if (e.key === "2") void handleRate("hard");
        if (e.key === "3") void handleRate("good");
        if (e.key === "4") void handleRate("easy");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [tab, currentCard, revealed, reviewing]);

  const activeSheet = sheets.find((s) => s.id === activeSheetId) ?? sheets[0] ?? null;

  async function handleDeleteSheet(sheetId: number) {
    try {
      setError(null);
      await api.deletePracticeSheet(sheetId);
      if (activeSheetId === sheetId) {
        setActiveSheetId(null);
      }
      setRevealState({});
      await loadStudyData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete practice sheet");
    }
  }

  return (
    <div className="workspace-col">
      <div className="section-bar">
        <div className="semester-tabs" role="tablist" aria-label="Study tools">
          <button
            role="tab"
            aria-selected={tab === "flashcards"}
            className={`semester-tab ${tab === "flashcards" ? "active" : ""}`}
            onClick={() => setTab("flashcards")}
          >
            FSRS Flashcards ({dueCards.length} due)
          </button>
          <button
            role="tab"
            aria-selected={tab === "practice"}
            className={`semester-tab ${tab === "practice" ? "active" : ""}`}
            onClick={() => setTab("practice")}
          >
            Practice Sheets ({sheets.length})
          </button>
        </div>

        <select
          className="input"
          style={{ width: 200 }}
          value={courseFilter}
          onChange={(e) => setCourseFilter(e.target.value)}
        >
          <option value="">All courses</option>
          {courses.map((c) => (
            <option key={c.id} value={c.id}>
              {parseCourseMeta(c).code}
            </option>
          ))}
        </select>
      </div>

      {error && <div className="alert-bar">{error}</div>}

      {tab === "flashcards" ? (
        <section className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <span>Spaced Repetition Queue</span>
              <span className="panel-count tabular">
                {dueCards.length} due / {allCards.length} total
              </span>
            </h3>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              {currentCard && (
                <span className="row-meta mono">Space to reveal · 1–4 to rate</span>
              )}
              {allCards.length > 0 && (
                <button
                  className="btn btn-sm"
                  onClick={() => setShowAllCards((v) => !v)}
                >
                  {showAllCards ? "Hide Sets" : `Manage Sets (${cardSets.length})`}
                </button>
              )}
            </div>
          </div>

          {!currentCard ? (
            <div className="empty-state">
              {allCards.length === 0
                ? "No flashcards yet. Open any course material, click Summary, and click + Generate Flashcards."
                : "All caught up for now. FSRS will bring cards back right before you forget them."}
            </div>
          ) : (
            <div className="flashcard-stage">
              <div className="flashcard-meta">
                {currentCard.course_shortname && (
                  <span
                    className="code-label"
                    style={{
                      backgroundColor: getCourseColor(currentCard.course_shortname).soft,
                      color: getCourseColor(currentCard.course_shortname).hex,
                    }}
                  >
                    <span
                      className="code-dot"
                      style={{ backgroundColor: getCourseColor(currentCard.course_shortname).hex }}
                    />
                    {formatShortCode(currentCard.course_shortname)}
                  </span>
                )}
                {currentCard.source_citation && (
                  <span className="row-meta">{currentCard.source_citation}</span>
                )}
                <span className="row-meta tabular" style={{ marginLeft: "auto" }}>
                  Reps: {currentCard.reps}
                </span>
                <button
                  className="btn btn-ghost"
                  title="Delete this flashcard"
                  onClick={() => void handleDeleteCard(currentCard.id)}
                >
                  Delete
                </button>
              </div>

              <div className="flashcard-face">
                <div className="mission-kicker">Prompt</div>
                <MarkdownMath content={currentCard.front_markdown} />
              </div>

              {revealed ? (
                <>
                  <div className="flashcard-face flashcard-back">
                    <div className="mission-kicker">Answer</div>
                    <MarkdownMath content={currentCard.back_markdown} />
                  </div>

                  <div className="rating-bar">
                    <button
                      className="btn rating-btn rating-again"
                      disabled={reviewing}
                      onClick={() => void handleRate("again")}
                    >
                      <span>1 · Again</span>
                    </button>
                    <button
                      className="btn rating-btn rating-hard"
                      disabled={reviewing}
                      onClick={() => void handleRate("hard")}
                    >
                      <span>2 · Hard</span>
                    </button>
                    <button
                      className="btn rating-btn rating-good"
                      disabled={reviewing}
                      onClick={() => void handleRate("good")}
                    >
                      <span>3 · Good</span>
                    </button>
                    <button
                      className="btn rating-btn rating-easy"
                      disabled={reviewing}
                      onClick={() => void handleRate("easy")}
                    >
                      <span>4 · Easy</span>
                    </button>
                  </div>
                </>
              ) : (
                <div style={{ marginTop: 16 }}>
                  <button className="btn btn-primary" onClick={() => setRevealed(true)}>
                    Show Answer
                  </button>
                </div>
              )}
            </div>
          )}

          {showAllCards && cardSets.length > 0 && (
            <div style={{ borderTop: "1px solid var(--border-subtle)" }}>
              {cardSets.map((set) => {
                const code = formatShortCode(set.courseShortname);
                const color = getCourseColor(set.courseShortname);
                return (
                  <div key={set.key}>
                    <div
                      className="section-group-label"
                      style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        {code && (
                          <span
                            className="code-label"
                            style={{ backgroundColor: color.soft, color: color.hex }}
                          >
                            <span className="code-dot" style={{ backgroundColor: color.hex }} />
                            {code}
                          </span>
                        )}
                        <span>
                          {set.label} ({set.cards.length} {set.cards.length === 1 ? "card" : "cards"})
                        </span>
                      </div>
                      {set.materialId !== null && (
                        <button
                          className="btn btn-ghost"
                          style={{ color: "var(--signal-red)" }}
                          onClick={() => void handleDeleteCardSet(set.materialId!)}
                        >
                          Delete Set
                        </button>
                      )}
                    </div>
                    <div className="row-list">
                      {set.cards.map((c) => (
                        <div key={c.id} className="row-item">
                          <div className="row-main">
                            <div className="row-title">
                              {c.front_markdown.length > 140
                                ? `${c.front_markdown.slice(0, 137)}…`
                                : c.front_markdown}
                            </div>
                            <div className="row-meta tabular">
                              {c.source_citation || set.label} · Reps: {c.reps}
                            </div>
                          </div>
                          <div className="row-right">
                            <button
                              className="btn btn-ghost"
                              onClick={() => void handleDeleteCard(c.id)}
                            >
                              Delete
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      ) : (
        <div className="workspace-grid">
          <div className="workspace-col">
            <section className="panel">
              <div className="panel-header">
                <h3 className="panel-title">
                  <span>{activeSheet ? activeSheet.title : "Practice Problem Sheet"}</span>
                  {activeSheet && (
                    <span className="panel-count tabular">{activeSheet.problems.length} problems</span>
                  )}
                </h3>
              </div>

              {!activeSheet ? (
                <div className="empty-state">
                  No practice sheets yet. Open any course material (lecture or textbook chapter), click Summary, and
                  click <strong>+ Generate Practice Sheet</strong>.
                </div>
              ) : (
                <div className="row-list">
                  {activeSheet.problems.map((prob, idx) => {
                    const step = revealState[idx] || 0; // 0=none, 1=hint1, 2=hint2, 3=solution
                    return (
                      <div key={idx} className="problem-card">
                        <div className="problem-head">
                          <span className="mono" style={{ fontWeight: 600, fontSize: 12 }}>
                            Problem {idx + 1}
                          </span>
                          <span className="doc-tag">{prob.difficulty}</span>
                          <span className="row-meta" style={{ marginLeft: "auto" }}>
                            {prob.source_citation}
                          </span>
                        </div>

                        <MarkdownMath content={prob.prompt_markdown} />

                        {step >= 1 && (
                          <div className="hint-box">
                            <div className="mission-kicker">Hint 1</div>
                            <MarkdownMath content={prob.hint_1} />
                          </div>
                        )}
                        {step >= 2 && (
                          <div className="hint-box">
                            <div className="mission-kicker">Hint 2</div>
                            <MarkdownMath content={prob.hint_2} />
                          </div>
                        )}
                        {step >= 3 && (
                          <div className="solution-box">
                            <div className="mission-kicker">Worked Solution</div>
                            <MarkdownMath content={prob.solution_markdown} />
                          </div>
                        )}

                        <div className="problem-actions">
                          {step < 1 && (
                            <button
                              className="btn btn-sm"
                              onClick={() => setRevealState((s) => ({ ...s, [idx]: 1 }))}
                            >
                              Hint 1
                            </button>
                          )}
                          {step === 1 && (
                            <button
                              className="btn btn-sm"
                              onClick={() => setRevealState((s) => ({ ...s, [idx]: 2 }))}
                            >
                              Hint 2
                            </button>
                          )}
                          {step < 3 ? (
                            <button
                              className="btn btn-sm btn-primary"
                              onClick={() => setRevealState((s) => ({ ...s, [idx]: 3 }))}
                            >
                              Reveal Solution
                            </button>
                          ) : (
                            <button
                              className="btn btn-ghost"
                              onClick={() => setRevealState((s) => ({ ...s, [idx]: 0 }))}
                            >
                              Hide Solution
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </div>

          <div className="workspace-col">
            <section className="panel">
              <div className="panel-header">
                <h3 className="panel-title">
                  <span>Saved Sheets</span>
                  <span className="panel-count tabular">{sheets.length}</span>
                </h3>
              </div>
              {sheets.length === 0 ? (
                <div className="empty-state">Generated sheets appear here.</div>
              ) : (
                <div className="row-list">
                  {sheets.map((s) => {
                    const code = formatShortCode(s.course_shortname);
                    const color = getCourseColor(s.course_shortname);
                    const isSelected = activeSheet?.id === s.id;
                    return (
                      <div
                        key={s.id}
                        className="row-item"
                        style={{
                          cursor: "pointer",
                          background: isSelected ? "var(--bg-hover)" : undefined,
                        }}
                        onClick={() => {
                          setActiveSheetId(s.id);
                          setRevealState({});
                        }}
                      >
                        <div className="row-main">
                          <div className="row-heading">
                            {code && (
                              <span
                                className="code-label"
                                style={{ backgroundColor: color.soft, color: color.hex }}
                              >
                                <span className="code-dot" style={{ backgroundColor: color.hex }} />
                                {code}
                              </span>
                            )}
                            <span className="row-title">{s.title}</span>
                          </div>
                          <div className="row-meta tabular">
                            {s.problems.length} problems · {formatRelativeTime(s.created_at)}
                          </div>
                        </div>
                        <div className="row-right">
                          <button
                            className="btn btn-ghost"
                            title="Delete practice sheet"
                            onClick={(e) => {
                              e.stopPropagation();
                              void handleDeleteSheet(s.id);
                            }}
                          >
                            Delete
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
