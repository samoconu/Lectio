import { FormEvent, useEffect, useState } from "react";
import { api, ClassSession } from "../api";
import { getCourseColor } from "../utils/academic";
import { IconCalendar, IconPlus, IconUpload } from "./Icons";

interface ScheduleViewProps {
  onOpenCalendarSync: () => void;
}

const WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];

function formatTime12h(hhmm: string | null): string {
  if (!hhmm) return "";
  const [hStr, mStr] = hhmm.split(":");
  const h = Number(hStr);
  const ampm = h >= 12 ? "PM" : "AM";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${h12}:${mStr} ${ampm}`;
}

export function ScheduleView({ onOpenCalendarSync }: ScheduleViewProps) {
  const [sessions, setSessions] = useState<ClassSession[]>([]);
  const [showAdd, setShowAdd] = useState(false);
  const [importing, setImporting] = useState(false);
  const [editingRoomId, setEditingRoomId] = useState<number | null>(null);
  const [roomDraft, setRoomDraft] = useState("");
  const [error, setError] = useState<string | null>(null);

  // Add form state
  const [courseCode, setCourseCode] = useState("");
  const [section, setSection] = useState("");
  const [component, setComponent] = useState("Lecture");
  const [dayOfWeek, setDayOfWeek] = useState("0");
  const [startTime, setStartTime] = useState("10:15");
  const [endTime, setEndTime] = useState("11:30");
  const [location, setLocation] = useState("");

  async function loadSessions() {
    try {
      setError(null);
      const data = await api.listScheduleSessions();
      setSessions(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load schedule");
    }
  }

  useEffect(() => {
    void loadSessions();
  }, []);

  async function handleAdd(e: FormEvent) {
    e.preventDefault();
    if (!courseCode.trim()) return;
    try {
      await api.createScheduleSession({
        course_code: courseCode.trim().toUpperCase(),
        course_title: null,
        section: section.trim() || null,
        component,
        day_of_week: component === "Online" ? null : Number(dayOfWeek),
        start_time: component === "Online" ? null : startTime,
        end_time: component === "Online" ? null : endTime,
        location: location.trim() || null,
        term: "Winter 2027",
        start_date: "2027-01-11",
        end_date: "2027-04-12",
        excluded_dates: [
          "2027-03-01",
          "2027-03-02",
          "2027-03-03",
          "2027-03-04",
          "2027-03-05",
          "2027-03-26",
          "2027-03-29",
        ],
        timezone: "America/Toronto",
      });
      setCourseCode("");
      setSection("");
      setLocation("");
      setShowAdd(false);
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add class");
    }
  }

  async function handleSaveRoom(id: number) {
    try {
      await api.updateScheduleSession(id, { location: roomDraft });
      setEditingRoomId(null);
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update room");
    }
  }

  async function handleDelete(id: number) {
    try {
      await api.deleteScheduleSession(id);
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete class");
    }
  }

  async function handleImport(file: File | null) {
    if (!file) return;
    setImporting(true);
    setError(null);
    try {
      await api.importScheduleImage(file);
      await loadSessions();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Schedule image import failed");
    } finally {
      setImporting(false);
    }
  }

  const timedSessions = sessions.filter((s) => s.day_of_week !== null);
  const onlineSessions = sessions.filter((s) => s.day_of_week === null);

  return (
    <div className="workspace-col">
      <div className="section-bar">
        <div className="row-meta tabular" style={{ margin: 0 }}>
          {sessions.length > 0
            ? `${sessions[0].term} · ${sessions[0].start_date} to ${sessions[0].end_date} (Reading Week & Easter excluded)`
            : "Add your weekly timetable or import a Student Centre screenshot."}
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button className="btn btn-sm" onClick={onOpenCalendarSync}>
            <IconCalendar size={13} />
            <span>Sync Classes to Google Calendar</span>
          </button>
          <label className="btn btn-sm">
            <IconUpload size={13} />
            <span>{importing ? "Importing…" : "Import Screenshot"}</span>
            <input
              type="file"
              accept="image/*,.pdf"
              style={{ display: "none" }}
              onChange={(e) => void handleImport(e.target.files?.[0] || null)}
            />
          </label>
          <button className="btn btn-sm btn-primary" onClick={() => setShowAdd((v) => !v)}>
            {!showAdd && <IconPlus size={13} />}
            <span>{showAdd ? "Cancel" : "Add Class"}</span>
          </button>
        </div>
      </div>

      {error && <div className="alert-bar">{error}</div>}

      {showAdd && (
        <section className="panel">
          <form className="panel-body" onSubmit={(e) => void handleAdd(e)}>
            <div className="form-grid-2" style={{ marginBottom: 10 }}>
              <input
                className="input mono"
                placeholder="Course code (e.g. COMP 353)"
                value={courseCode}
                onChange={(e) => setCourseCode(e.target.value)}
                required
              />
              <input
                className="input"
                placeholder="Section (e.g. Y, G-X)"
                value={section}
                onChange={(e) => setSection(e.target.value)}
              />
            </div>
            <div className="form-grid-2" style={{ marginBottom: 10 }}>
              <select className="input" value={component} onChange={(e) => setComponent(e.target.value)}>
                <option value="Lecture">Lecture</option>
                <option value="Tutorial">Tutorial</option>
                <option value="Lab">Lab</option>
                <option value="Online">Online (Async)</option>
              </select>
              <input
                className="input"
                placeholder="Room / Building (optional, e.g. H-937)"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
              />
            </div>
            {component !== "Online" && (
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 10, marginBottom: 12 }}>
                <select className="input" value={dayOfWeek} onChange={(e) => setDayOfWeek(e.target.value)}>
                  {WEEKDAYS.map((d, i) => (
                    <option key={d} value={i}>
                      {d}
                    </option>
                  ))}
                </select>
                <input
                  className="input mono"
                  type="time"
                  value={startTime}
                  onChange={(e) => setStartTime(e.target.value)}
                  required
                />
                <input
                  className="input mono"
                  type="time"
                  value={endTime}
                  onChange={(e) => setEndTime(e.target.value)}
                  required
                />
              </div>
            )}
            <button className="btn btn-primary btn-sm" type="submit">
              Save Class Block
            </button>
          </form>
        </section>
      )}

      <section className="schedule-grid">
        {WEEKDAYS.map((dayName, dayIdx) => {
          const dayItems = timedSessions
            .filter((s) => s.day_of_week === dayIdx)
            .sort((a, b) => (a.start_time || "").localeCompare(b.start_time || ""));
          return (
            <div key={dayName} className="panel schedule-col">
              <div className="panel-header" style={{ padding: "10px 14px" }}>
                <span className="section-title">{dayName}</span>
                <span className="panel-count tabular">{dayItems.length}</span>
              </div>
              <div className="schedule-col-body">
                {dayItems.length === 0 ? (
                  <div className="row-meta" style={{ padding: "10px 4px" }}>
                    No classes
                  </div>
                ) : (
                  dayItems.map((s) => {
                    const color = getCourseColor(s.course_code);
                    return (
                      <div
                        key={s.id}
                        className="schedule-block"
                        style={{ borderLeft: `3px solid ${color.hex}` }}
                      >
                        <div className="schedule-block-top">
                          <span className="mono" style={{ fontWeight: 600, fontSize: 12.5, color: color.hex }}>
                            {s.course_code}
                          </span>
                          <span className="doc-tag">{s.component}</span>
                        </div>
                        <div className="schedule-time tabular">
                          {formatTime12h(s.start_time)} – {formatTime12h(s.end_time)}
                        </div>
                        <div className="row-meta" style={{ marginTop: 2 }}>
                          {s.section ? `Sec ${s.section}` : ""}
                          {s.location ? ` · ${s.location}` : ""}
                        </div>

                        {editingRoomId === s.id ? (
                          <div style={{ display: "flex", gap: 4, marginTop: 6 }}>
                            <input
                              className="input"
                              style={{ height: 26, fontSize: 12 }}
                              placeholder="Room (e.g. H-937)"
                              value={roomDraft}
                              onChange={(e) => setRoomDraft(e.target.value)}
                            />
                            <button className="btn btn-sm btn-primary" onClick={() => void handleSaveRoom(s.id)}>
                              Save
                            </button>
                          </div>
                        ) : (
                          <div style={{ display: "flex", gap: 6, marginTop: 6 }}>
                            <button
                              className="btn btn-ghost"
                              style={{ height: 22, padding: "0 4px", fontSize: 11 }}
                              onClick={() => {
                                setEditingRoomId(s.id);
                                setRoomDraft(s.location || "");
                              }}
                            >
                              {s.location ? "Edit Room" : "+ Room"}
                            </button>
                            <button
                              className="btn btn-ghost"
                              style={{ height: 22, padding: "0 4px", fontSize: 11 }}
                              onClick={() => void handleDelete(s.id)}
                            >
                              Delete
                            </button>
                          </div>
                        )}
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          );
        })}
      </section>

      {onlineSessions.length > 0 && (
        <section className="panel">
          <div className="panel-header">
            <h3 className="panel-title">
              <span>Online / Asynchronous Courses</span>
              <span className="panel-count tabular">{onlineSessions.length}</span>
            </h3>
          </div>
          <div className="row-list">
            {onlineSessions.map((s) => {
              const color = getCourseColor(s.course_code);
              return (
                <div key={s.id} className="row-item">
                  <div className="row-main">
                    <div className="row-heading">
                      <span className="code-label" style={{ backgroundColor: color.soft, color: color.hex }}>
                        <span className="code-dot" style={{ backgroundColor: color.hex }} />
                        {s.course_code}
                      </span>
                      <span className="row-title">
                        {s.course_title || `${s.course_code} (${s.section || "Online"})`}
                      </span>
                    </div>
                    <div className="row-meta tabular">
                      {s.section ? `Sec ${s.section} · ` : ""}
                      Online · {s.start_date} to {s.end_date}
                    </div>
                  </div>
                  <div className="row-right">
                    <button className="btn btn-ghost" onClick={() => void handleDelete(s.id)}>
                      Delete
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
