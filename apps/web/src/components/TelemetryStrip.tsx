import type { Deadline } from "../api";

interface TelemetryStripProps {
  activeTerm: string;
  activeCourseCount: number;
  totalMaterials: number;
  upcomingDeadlines: Deadline[];
  pendingCount: number;
  flashcardsDueCount: number;
  onOpenDeadlines: () => void;
  onOpenStudy: () => void;
}

export function TelemetryStrip({
  activeTerm,
  activeCourseCount,
  totalMaterials,
  upcomingDeadlines,
  pendingCount,
  flashcardsDueCount,
  onOpenDeadlines,
  onOpenStudy,
}: TelemetryStripProps) {
  const now = Date.now();
  const due7d = upcomingDeadlines.filter((d) => {
    const diff = new Date(d.due_at).getTime() - now;
    return diff >= 0 && diff <= 7 * 24 * 60 * 60 * 1000;
  });
  const due24h = due7d.filter((d) => new Date(d.due_at).getTime() - now <= 24 * 60 * 60 * 1000);
  const weekRatio = upcomingDeadlines.length
    ? Math.min(100, Math.round((due7d.length / Math.max(upcomingDeadlines.length, 1)) * 100))
    : 0;
  const confirmedRatio =
    upcomingDeadlines.length + pendingCount > 0
      ? Math.round((upcomingDeadlines.length / (upcomingDeadlines.length + pendingCount)) * 100)
      : 100;

  return (
    <section className="telemetry-strip" aria-label="Academic telemetry">
      <div className="telemetry-cell">
        <div className="telemetry-label">Active Term</div>
        <div className="telemetry-value">{activeTerm}</div>
        <div className="telemetry-sub tabular">
          {activeCourseCount} {activeCourseCount === 1 ? "course" : "courses"} · {totalMaterials} files
        </div>
        <div className="telemetry-track">
          <div className="telemetry-fill" style={{ width: activeCourseCount > 0 ? "100%" : "0%" }} />
        </div>
      </div>

      <button className="telemetry-cell telemetry-interactive" onClick={onOpenDeadlines}>
        <div className="telemetry-label">Due Next 7 Days</div>
        <div className={`telemetry-value tabular ${due24h.length > 0 ? "urgent" : ""}`}>
          {due7d.length}
        </div>
        <div className="telemetry-sub tabular">
          {due24h.length > 0 ? `${due24h.length} within 24h` : `${upcomingDeadlines.length} total upcoming`}
        </div>
        <div className="telemetry-track">
          <div
            className={`telemetry-fill ${due24h.length > 0 ? "red" : "amber"}`}
            style={{ width: `${weekRatio}%` }}
          />
        </div>
      </button>

      <div className="telemetry-cell">
        <div className="telemetry-label">Schedule Integrity</div>
        <div className="telemetry-value tabular">{confirmedRatio}%</div>
        <div className="telemetry-sub">
          {pendingCount > 0 ? `${pendingCount} awaiting confirmation` : "All dates confirmed"}
        </div>
        <div className="telemetry-track">
          <div
            className={`telemetry-fill ${pendingCount > 0 ? "amber" : "green"}`}
            style={{ width: `${confirmedRatio}%` }}
          />
        </div>
      </div>

      <button className="telemetry-cell telemetry-interactive" onClick={onOpenStudy}>
        <div className="telemetry-label">Flashcards Due</div>
        <div className="telemetry-value tabular">{flashcardsDueCount}</div>
        <div className="telemetry-sub">
          {flashcardsDueCount > 0 ? "Ready for FSRS review →" : "All caught up"}
        </div>
        <div className="telemetry-track">
          <div
            className={`telemetry-fill ${flashcardsDueCount > 0 ? "amber" : "green"}`}
            style={{ width: flashcardsDueCount > 0 ? "65%" : "100%" }}
          />
        </div>
      </button>
    </section>
  );
}
