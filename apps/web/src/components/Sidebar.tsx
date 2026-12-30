import { api, Course, SyncRun } from "../api";
import { formatRelativeTime, getCourseColor, parseCourseMeta } from "../utils/academic";
import {
  IconBell,
  IconBook,
  IconCalendar,
  IconClock,
  IconFolder,
  IconGrid,
  IconMessage,
  IconUser,
  LectioLogo,
} from "./Icons";

export type NavSection =
  | "overview"
  | "schedule"
  | "assistant"
  | "study"
  | "deadlines"
  | "materials"
  | "announcements"
  | "profile";

interface SidebarProps {
  activeSection: NavSection;
  selectedCourseId: number | null;
  courses: Course[];
  selectedTerm: string;
  flashcardsDueCount: number;
  deadlineCount: number;
  materialCount: number;
  announcementCount: number;
  latestSync: SyncRun | null;
  mobileOpen: boolean;
  onSelectSection: (section: NavSection) => void;
  onSelectCourse: (courseId: number) => void;
  onOpenCalendarSync: () => void;
  onCloseMobile: () => void;
}

export function Sidebar({
  activeSection,
  selectedCourseId,
  courses,
  selectedTerm,
  flashcardsDueCount,
  deadlineCount,
  materialCount,
  announcementCount,
  latestSync,
  mobileOpen,
  onSelectSection,
  onSelectCourse,
  onOpenCalendarSync,
  onCloseMobile,
}: SidebarProps) {
  const termCourses =
    selectedTerm === "All"
      ? courses
      : courses.filter((c) => parseCourseMeta(c).term === selectedTerm);

  const dotClass =
    latestSync?.status === "succeeded"
      ? "ok"
      : latestSync?.status === "failed"
        ? "err"
        : "";

  return (
    <>
      {mobileOpen && <div className="sidebar-backdrop" onClick={onCloseMobile} />}
      <aside className={`sidebar ${mobileOpen ? "open" : ""}`} aria-label="Workspace navigation">
        <div className="sidebar-brand">
          <button
            className="wordmark"
            onClick={() => {
              onSelectSection("overview");
              onCloseMobile();
            }}
          >
            <LectioLogo size={24} />
            <span>Lectio</span>
          </button>
          <span className="sidebar-term mono">{selectedTerm}</span>
        </div>

        <nav className="sidebar-nav">
          <div className="sidebar-group-label">Workspace</div>
          <button
            className={`nav-item ${selectedCourseId === null && activeSection === "overview" ? "active" : ""}`}
            onClick={() => {
              onSelectSection("overview");
              onCloseMobile();
            }}
          >
            <IconGrid size={15} />
            <span className="nav-label">Overview</span>
          </button>
          <button
            className={`nav-item ${selectedCourseId === null && activeSection === "schedule" ? "active" : ""}`}
            onClick={() => {
              onSelectSection("schedule");
              onCloseMobile();
            }}
          >
            <IconCalendar size={15} />
            <span className="nav-label">Schedule</span>
          </button>
          <button
            className={`nav-item ${selectedCourseId === null && activeSection === "assistant" ? "active" : ""}`}
            onClick={() => {
              onSelectSection("assistant");
              onCloseMobile();
            }}
          >
            <IconMessage size={15} />
            <span className="nav-label">Ask Lectio</span>
          </button>
          <button
            className={`nav-item ${selectedCourseId === null && activeSection === "study" ? "active" : ""}`}
            onClick={() => {
              onSelectSection("study");
              onCloseMobile();
            }}
          >
            <IconBook size={15} />
            <span className="nav-label">Study</span>
            {flashcardsDueCount > 0 && <span className="nav-count tabular">{flashcardsDueCount}</span>}
          </button>
          <button
            className={`nav-item ${selectedCourseId === null && activeSection === "deadlines" ? "active" : ""}`}
            onClick={() => {
              onSelectSection("deadlines");
              onCloseMobile();
            }}
          >
            <IconClock size={15} />
            <span className="nav-label">Deadlines</span>
            {deadlineCount > 0 && <span className="nav-count tabular">{deadlineCount}</span>}
          </button>
          <button
            className={`nav-item ${selectedCourseId === null && activeSection === "materials" ? "active" : ""}`}
            onClick={() => {
              onSelectSection("materials");
              onCloseMobile();
            }}
          >
            <IconFolder size={15} />
            <span className="nav-label">Materials</span>
            {materialCount > 0 && <span className="nav-count tabular">{materialCount}</span>}
          </button>
          <button
            className={`nav-item ${selectedCourseId === null && activeSection === "announcements" ? "active" : ""}`}
            onClick={() => {
              onSelectSection("announcements");
              onCloseMobile();
            }}
          >
            <IconBell size={15} />
            <span className="nav-label">Announcements</span>
            {announcementCount > 0 && <span className="nav-count tabular">{announcementCount}</span>}
          </button>

          <div className="sidebar-group-label" style={{ marginTop: 18 }}>
            Courses · {selectedTerm}
          </div>
          {termCourses.length === 0 ? (
            <div className="sidebar-empty">No courses in view</div>
          ) : (
            termCourses.map((c) => {
              const meta = parseCourseMeta(c);
              const color = getCourseColor(c.shortname);
              return (
                <button
                  key={c.id}
                  className={`nav-item ${selectedCourseId === c.id ? "active" : ""}`}
                  onClick={() => {
                    onSelectCourse(c.id);
                    onCloseMobile();
                  }}
                >
                  <span className="course-dot" style={{ backgroundColor: color.hex }} />
                  <span className="nav-label mono" style={{ fontSize: 12.5 }}>
                    {meta.code}
                  </span>
                  {c.deadline_count > 0 && (
                    <span className="nav-count tabular">{c.deadline_count}</span>
                  )}
                </button>
              );
            })
          )}
        </nav>

        <div className="sidebar-footer">
          <button
            className={`nav-item ${selectedCourseId === null && activeSection === "profile" ? "active" : ""}`}
            style={{ padding: "6px 8px", marginBottom: 4 }}
            onClick={() => {
              onSelectSection("profile");
              onCloseMobile();
            }}
          >
            <IconUser size={15} />
            <span className="nav-label">Student Profile</span>
          </button>
          <button
            className="sidebar-footer-link"
            style={{ background: "none", border: "none", padding: 0, cursor: "pointer", textAlign: "left" }}
            onClick={() => {
              onOpenCalendarSync();
              onCloseMobile();
            }}
          >
            <IconCalendar size={14} />
            <span>Sync Google Calendar</span>
          </button>
          {latestSync && (
            <div className="sidebar-sync-line tabular">
              <span className={`status-dot ${dotClass}`} />
              <span>Synced {formatRelativeTime(latestSync.finished_at || latestSync.started_at)}</span>
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
