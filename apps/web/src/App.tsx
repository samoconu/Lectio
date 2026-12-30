import { useEffect, useMemo, useState } from "react";
import { api, CourseDetail, DashboardData } from "./api";
import { AnnouncementsPanel } from "./components/AnnouncementsPanel";
import { AssistantView } from "./components/AssistantView";
import { CalendarSyncModal } from "./components/CalendarSyncModal";
import { CourseDetailView } from "./components/CourseDetailView";
import { DeadlinesPanel } from "./components/DeadlinesPanel";
import { IconBook, IconClock, IconGrid, IconMessage, IconUser } from "./components/Icons";
import { LoginGate } from "./components/LoginGate";
import { MissionTimeline } from "./components/MissionTimeline";
import { ProfileView } from "./components/ProfileView";
import { RecentMaterialsPanel } from "./components/RecentMaterialsPanel";
import { ScheduleView } from "./components/ScheduleView";
import { SemesterCourses } from "./components/SemesterCourses";
import { NavSection, Sidebar } from "./components/Sidebar";
import { StudyHubView } from "./components/StudyHubView";
import { StudyStatusPanel } from "./components/StudyStatusPanel";
import { TelemetryStrip } from "./components/TelemetryStrip";
import { TodaysFocusPanel } from "./components/TodaysFocusPanel";
import { TopBar } from "./components/TopBar";
import {
  formatShortCode,
  getCourseColor,
  getDeadlineCountdown,
  getSortedTerms,
  parseCourseMeta,
} from "./utils/academic";

function formatTodayKicker(): string {
  return new Date().toLocaleDateString(undefined, {
    weekday: "long",
    month: "short",
    day: "numeric",
  });
}

const SECTION_LABELS: Record<NavSection, string> = {
  overview: "Academic Overview",
  schedule: "Weekly Schedule",
  assistant: "Ask Lectio",
  study: "Study & Practice",
  deadlines: "Deadlines",
  materials: "Course Materials",
  announcements: "Announcements",
  profile: "Student Profile",
};

export default function App() {
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [authenticated, setAuthenticated] = useState(true);
  const [activeSection, setActiveSection] = useState<NavSection>("overview");
  const [selectedTerm, setSelectedTerm] = useState<string>("");
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(null);
  const [courseDetail, setCourseDetail] = useState<CourseDetail | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [calendarModalOpen, setCalendarModalOpen] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const terms = useMemo(
    () => (dashboard ? getSortedTerms(dashboard.courses) : []),
    [dashboard]
  );

  useEffect(() => {
    if (terms.length > 0 && !selectedTerm) {
      setSelectedTerm(terms[0]);
    }
  }, [terms, selectedTerm]);

  async function loadDashboard() {
    try {
      setError(null);
      const data = await api.getDashboard();
      setDashboard(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    }
  }

  async function loadCourse(id: number) {
    try {
      setError(null);
      const detail = await api.getCourseDetail(id);
      setCourseDetail(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load course");
    }
  }

  useEffect(() => {
    void (async () => {
      try {
        const status = await api.getAuthStatus();
        setAuthenticated(status.authenticated);
        if (status.authenticated) {
          await loadDashboard();
        }
      } catch {
        // Fallback if backend unreachable: show dashboard error banner
        await loadDashboard();
      } finally {
        setAuthChecked(true);
      }
    })();
  }, []);

  useEffect(() => {
    if (selectedCourseId !== null) {
      void loadCourse(selectedCourseId);
    } else {
      setCourseDetail(null);
    }
  }, [selectedCourseId]);

  async function handleSync() {
    setSyncing(true);
    setError(null);
    try {
      await api.syncMoodle(false);
      await loadDashboard();
      if (selectedCourseId !== null) {
        await loadCourse(selectedCourseId);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Moodle sync failed");
    } finally {
      setSyncing(false);
    }
  }

  async function handleCreateDeadline(payload: {
    course_id: number | null;
    title: string;
    due_at: string;
  }) {
    try {
      setError(null);
      await api.createDeadline(payload);
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create deadline");
    }
  }

  async function handlePatchDeadline(id: number, patch: { status?: string; is_muted?: boolean }) {
    try {
      setError(null);
      await api.patchDeadline(id, patch);
      await loadDashboard();
      if (selectedCourseId !== null) {
        await loadCourse(selectedCourseId);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update deadline");
    }
  }

  async function handleSaveMutePatterns(patterns: string) {
    if (!courseDetail) return;
    try {
      setError(null);
      await api.patchCourse(courseDetail.course.id, { muted_patterns: patterns });
      await loadCourse(courseDetail.course.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save mute patterns");
    }
  }

  async function handleChangeStudyMode(study_mode: "balanced" | "theory" | "math") {
    if (!courseDetail) return;
    try {
      setError(null);
      await api.patchCourse(courseDetail.course.id, { study_mode });
      await loadCourse(courseDetail.course.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update study mode");
    }
  }

  async function handleFileUpload(file: File) {
    if (!courseDetail) return;
    try {
      setError(null);
      await api.uploadMaterial(courseDetail.course.id, file);
      await loadCourse(courseDetail.course.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    }
  }

  async function handleScanAnnouncements() {
    const res = await api.scanAnnouncements();
    await loadDashboard();
    return res;
  }

  const currentTerm = selectedTerm || terms[0] || "All";
  const activeTermLabel = currentTerm !== "All" ? currentTerm : terms[0] || "Current";

  const activeTermCourses = useMemo(() => {
    if (!dashboard) return [];
    if (!selectedTerm || selectedTerm === "All") return dashboard.courses;
    return dashboard.courses.filter((c) => parseCourseMeta(c).term === selectedTerm);
  }, [dashboard, selectedTerm]);

  const activeTermCourseIds = useMemo(
    () => new Set(activeTermCourses.map((c) => c.id)),
    [activeTermCourses]
  );

  const totalTermMaterials = useMemo(
    () => activeTermCourses.reduce((sum, c) => sum + c.material_count, 0),
    [activeTermCourses]
  );

  const filteredMaterials = useMemo(() => {
    if (!dashboard) return [];
    if (!selectedTerm || selectedTerm === "All") return dashboard.recent_materials;
    return dashboard.recent_materials.filter((m) => activeTermCourseIds.has(m.course_id));
  }, [dashboard, selectedTerm, activeTermCourseIds]);

  const filteredAnnouncements = useMemo(() => {
    if (!dashboard) return [];
    if (!selectedTerm || selectedTerm === "All") return dashboard.recent_announcements;
    return dashboard.recent_announcements.filter((a) => activeTermCourseIds.has(a.course_id));
  }, [dashboard, selectedTerm, activeTermCourseIds]);

  const detailMeta = courseDetail ? parseCourseMeta(courseDetail.course) : null;

  function handleSelectSection(section: NavSection) {
    setSelectedCourseId(null);
    setActiveSection(section);
  }

  if (authChecked && !authenticated) {
    return (
      <LoginGate
        onAuthenticated={() => {
          setAuthenticated(true);
          void loadDashboard();
        }}
      />
    );
  }

  return (
    <div className="app-layout">
      <Sidebar
        activeSection={activeSection}
        selectedCourseId={selectedCourseId}
        courses={dashboard?.courses ?? []}
        selectedTerm={currentTerm}
        flashcardsDueCount={dashboard?.flashcards_due_count ?? 0}
        deadlineCount={dashboard?.upcoming_deadlines.length ?? 0}
        materialCount={filteredMaterials.length}
        announcementCount={filteredAnnouncements.length}
        latestSync={dashboard?.latest_sync ?? null}
        mobileOpen={mobileMenuOpen}
        onSelectSection={handleSelectSection}
        onSelectCourse={setSelectedCourseId}
        onOpenCalendarSync={() => setCalendarModalOpen(true)}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <div className="app-main">
        <TopBar
          sectionTitle={SECTION_LABELS[activeSection]}
          breadcrumbTerm={detailMeta?.term}
          breadcrumbCourse={detailMeta?.code}
          latestSync={dashboard?.latest_sync ?? null}
          syncing={syncing}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
          onNavigateHome={() => handleSelectSection("overview")}
          onSync={() => void handleSync()}
        />

        <main className="main-content">
          <div className="workspace-container">
            {error && (
              <div className="alert-bar" role="alert">
                <span>{error}</span>
                <button className="btn btn-ghost" onClick={() => setError(null)}>
                  Dismiss
                </button>
              </div>
            )}

            {selectedCourseId !== null && courseDetail ? (
              <CourseDetailView
                key={courseDetail.course.id}
                detail={courseDetail}
                onBack={() => handleSelectSection("overview")}
                onUploadMaterial={handleFileUpload}
                onSaveMutePatterns={handleSaveMutePatterns}
                onChangeStudyMode={handleChangeStudyMode}
                onPatchDeadline={handlePatchDeadline}
                onMaterialAnalyzed={async () => {
                  await loadCourse(courseDetail.course.id);
                  await loadDashboard();
                }}
              />
            ) : (
              <>
                <div className="mission-header">
                  <div>
                    <div className="mission-kicker">
                      {formatTodayKicker()} · Concordia University
                    </div>
                    <h1 className="mission-title">{SECTION_LABELS[activeSection]}</h1>
                  </div>

                  {terms.length > 0 && (
                    <div className="semester-tabs" role="tablist" aria-label="Filter by semester">
                      {terms.map((term) => (
                        <button
                          key={term}
                          role="tab"
                          aria-selected={currentTerm === term}
                          className={`semester-tab ${currentTerm === term ? "active" : ""}`}
                          onClick={() => setSelectedTerm(term)}
                        >
                          {term}
                        </button>
                      ))}
                      {terms.length > 1 && (
                        <button
                          role="tab"
                          aria-selected={currentTerm === "All"}
                          className={`semester-tab ${currentTerm === "All" ? "active" : ""}`}
                          onClick={() => setSelectedTerm("All")}
                        >
                          All
                        </button>
                      )}
                    </div>
                  )}
                </div>

                {activeSection === "overview" && (
                  <>
                    {dashboard && dashboard.upcoming_deadlines.length > 0 && (() => {
                      const next = dashboard.upcoming_deadlines[0];
                      const nextCountdown = getDeadlineCountdown(next.due_at);
                      const nextCode = formatShortCode(next.course_shortname);
                      const nextColor = getCourseColor(next.course_shortname);
                      return (
                        <button
                          className="next-up-bar"
                          onClick={() => handleSelectSection("deadlines")}
                        >
                          <span className="next-up-kicker">NEXT UP</span>
                          {nextCode && (
                            <span
                              className="code-label"
                              style={{ backgroundColor: nextColor.soft, color: nextColor.hex }}
                            >
                              <span className="code-dot" style={{ backgroundColor: nextColor.hex }} />
                              {nextCode}
                            </span>
                          )}
                          <span className="next-up-title">{next.title}</span>
                          <span className={`countdown tabular ${nextCountdown.urgency}`} style={{ marginLeft: "auto" }}>
                            in {nextCountdown.label}
                          </span>
                        </button>
                      );
                    })()}

                    <TelemetryStrip
                      activeTerm={activeTermLabel}
                      activeCourseCount={activeTermCourses.length}
                      totalMaterials={totalTermMaterials}
                      upcomingDeadlines={dashboard?.upcoming_deadlines ?? []}
                      pendingCount={dashboard?.pending_deadlines.length ?? 0}
                      flashcardsDueCount={dashboard?.flashcards_due_count ?? 0}
                      onOpenDeadlines={() => handleSelectSection("deadlines")}
                      onOpenStudy={() => handleSelectSection("study")}
                    />

                    <MissionTimeline
                      deadlines={dashboard?.upcoming_deadlines ?? []}
                      onSelectDeadlineDay={() => setActiveSection("deadlines")}
                    />

                    <TodaysFocusPanel
                      focus={dashboard?.todays_focus ?? null}
                      onSelectCourse={setSelectedCourseId}
                      onOpenDeadlines={() => handleSelectSection("deadlines")}
                    />

                    <SemesterCourses
                      courses={dashboard?.courses ?? []}
                      selectedTerm={currentTerm}
                      onSelectCourse={setSelectedCourseId}
                    />

                    <div className="workspace-grid">
                      <div className="workspace-col">
                        <DeadlinesPanel
                          deadlines={dashboard?.upcoming_deadlines ?? []}
                          courses={dashboard?.courses ?? []}
                          onCreate={handleCreateDeadline}
                          onPatch={handlePatchDeadline}
                        />
                        <RecentMaterialsPanel materials={filteredMaterials} />
                      </div>

                      <div className="workspace-col">
                        <AnnouncementsPanel
                          announcements={filteredAnnouncements}
                          onScanDates={handleScanAnnouncements}
                        />
                        <StudyStatusPanel
                          flashcardsDueCount={dashboard?.flashcards_due_count ?? 0}
                          pendingDeadlines={dashboard?.pending_deadlines ?? []}
                          onOpenStudy={() => handleSelectSection("study")}
                          onConfirmDeadline={(id) => handlePatchDeadline(id, { status: "confirmed" })}
                          onDismissDeadline={(id) => handlePatchDeadline(id, { status: "dismissed" })}
                        />
                      </div>
                    </div>
                  </>
                )}

                {activeSection === "schedule" && (
                  <ScheduleView onOpenCalendarSync={() => setCalendarModalOpen(true)} />
                )}

                {activeSection === "assistant" && (
                  <AssistantView courses={dashboard?.courses ?? []} />
                )}

                {activeSection === "study" && (
                  <StudyHubView
                    courses={dashboard?.courses ?? []}
                    onQueueChanged={loadDashboard}
                  />
                )}

                {activeSection === "deadlines" && (
                  <div className="workspace-col">
                    <MissionTimeline deadlines={dashboard?.upcoming_deadlines ?? []} />
                    <DeadlinesPanel
                      deadlines={dashboard?.upcoming_deadlines ?? []}
                      courses={dashboard?.courses ?? []}
                      onCreate={handleCreateDeadline}
                      onPatch={handlePatchDeadline}
                    />
                  </div>
                )}

                {activeSection === "materials" && (
                  <RecentMaterialsPanel materials={filteredMaterials} limit={50} />
                )}

                {activeSection === "announcements" && (
                  <AnnouncementsPanel
                    announcements={filteredAnnouncements}
                    limit={50}
                    onScanDates={handleScanAnnouncements}
                  />
                )}

                {activeSection === "profile" && <ProfileView />}
              </>
            )}
          </div>
        </main>

        <nav className="mobile-tabbar" aria-label="Mobile navigation">
          <button
            className={`mobile-tab ${selectedCourseId === null && activeSection === "overview" ? "active" : ""}`}
            onClick={() => handleSelectSection("overview")}
          >
            <IconGrid size={18} />
            <span>Overview</span>
          </button>
          <button
            className={`mobile-tab ${selectedCourseId === null && activeSection === "assistant" ? "active" : ""}`}
            onClick={() => handleSelectSection("assistant")}
          >
            <IconMessage size={18} />
            <span>Ask</span>
          </button>
          <button
            className={`mobile-tab ${selectedCourseId === null && activeSection === "study" ? "active" : ""}`}
            onClick={() => handleSelectSection("study")}
          >
            <IconBook size={18} />
            <span>Study</span>
          </button>
          <button
            className={`mobile-tab ${selectedCourseId === null && activeSection === "deadlines" ? "active" : ""}`}
            onClick={() => handleSelectSection("deadlines")}
          >
            <IconClock size={18} />
            <span>Due</span>
          </button>
          <button
            className={`mobile-tab ${selectedCourseId === null && activeSection === "profile" ? "active" : ""}`}
            onClick={() => handleSelectSection("profile")}
          >
            <IconUser size={18} />
            <span>Profile</span>
          </button>
        </nav>
      </div>
      {calendarModalOpen && <CalendarSyncModal onClose={() => setCalendarModalOpen(false)} />}
    </div>
  );
}
