import { FormEvent, useState } from "react";
import type { Course, Deadline } from "../api";
import {
  formatShortCode,
  formatTimestamp,
  getCourseColor,
  getDeadlineCountdown,
  parseCourseMeta,
} from "../utils/academic";
import { IconCheck, IconPlus } from "./Icons";

interface DeadlinesPanelProps {
  deadlines: Deadline[];
  courses: Course[];
  onCreate: (payload: { course_id: number | null; title: string; due_at: string }) => Promise<void>;
  onPatch: (id: number, patch: { status?: string; is_muted?: boolean }) => Promise<void>;
}

export function DeadlinesPanel({ deadlines, courses, onCreate, onPatch }: DeadlinesPanelProps) {
  const [showAdd, setShowAdd] = useState(false);
  const [title, setTitle] = useState("");
  const [dueAt, setDueAt] = useState("");
  const [courseId, setCourseId] = useState("");

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!title.trim() || !dueAt) return;
    await onCreate({
      course_id: courseId ? Number(courseId) : null,
      title: title.trim(),
      due_at: new Date(dueAt).toISOString(),
    });
    setTitle("");
    setDueAt("");
    setShowAdd(false);
  }

  return (
    <section className="panel">
      <div className="panel-header">
        <h3 className="panel-title">
          <span>Upcoming Deadlines</span>
          <span className="panel-count tabular">{deadlines.length}</span>
        </h3>
        <button className="btn btn-sm" onClick={() => setShowAdd((v) => !v)}>
          {!showAdd && <IconPlus size={13} />}
          <span>{showAdd ? "Cancel" : "Add"}</span>
        </button>
      </div>

      {showAdd && (
        <form className="drawer-form" onSubmit={(e) => void handleSubmit(e)}>
          <input
            className="input"
            placeholder="Assignment or exam title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
          />
          <input
            className="input"
            type="datetime-local"
            value={dueAt}
            onChange={(e) => setDueAt(e.target.value)}
            required
          />
          <select className="input" value={courseId} onChange={(e) => setCourseId(e.target.value)}>
            <option value="">General</option>
            {courses.map((c) => (
              <option key={c.id} value={c.id}>
                {parseCourseMeta(c).code}
              </option>
            ))}
          </select>
          <button className="btn btn-primary" type="submit">
            Save
          </button>
        </form>
      )}

      {deadlines.length === 0 ? (
        <div className="empty-state">No upcoming confirmed deadlines.</div>
      ) : (
        <div className="row-list">
          {deadlines.map((d) => {
            const { label, urgency } = getDeadlineCountdown(d.due_at);
            const code = formatShortCode(d.course_shortname);
            const color = getCourseColor(d.course_shortname);
            return (
              <div key={d.id} className={`row-item urgency-${urgency}`}>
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
                    {formatTimestamp(d.due_at)} · {d.source_type.replace("_", " ")}
                  </div>
                </div>
                <div className="row-right">
                  <span className={`countdown tabular ${urgency}`}>{label}</span>
                  <button
                    className="btn btn-ghost"
                    title="Mark completed"
                    onClick={() => void onPatch(d.id, { status: "completed" })}
                  >
                    <IconCheck size={13} />
                    <span>Done</span>
                  </button>
                  <button
                    className="btn btn-ghost"
                    title="Mute deadline"
                    onClick={() => void onPatch(d.id, { is_muted: true })}
                  >
                    Mute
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
