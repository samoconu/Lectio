const rawApiBase = import.meta.env.VITE_API_BASE_URL;
export const API_BASE =
  rawApiBase !== undefined ? rawApiBase.replace(/\/$/, "") : "http://localhost:8000";

export interface Course {
  id: number;
  moodle_id: number | null;
  shortname: string;
  fullname: string;
  term: string | null;
  study_mode: "balanced" | "theory" | "math";
  is_active: boolean;
  muted_patterns: string | null;
  material_count: number;
  announcement_count: number;
  deadline_count: number;
}

export interface Material {
  id: number;
  course_id: number;
  course_shortname: string | null;
  moodle_module_id: number | null;
  section_name: string | null;
  title: string;
  filename: string;
  mime_type: string | null;
  file_size: number | null;
  source_url: string | null;
  storage_key: string | null;
  content_sha256: string | null;
  doc_type: string;
  has_insight: boolean;
  is_stale: boolean;
  remote_modified_at: string | null;
  updated_at: string;
}

export interface Announcement {
  id: number;
  course_id: number;
  course_shortname: string | null;
  title: string;
  body_text: string;
  author: string | null;
  source_url: string | null;
  posted_at: string;
  is_scanned: boolean;
}

export interface AnnouncementScanResponse {
  scanned_count: number;
  deadlines_found: number;
  model_name: string | null;
}

export interface Deadline {
  id: number;
  course_id: number | null;
  course_shortname: string | null;
  title: string;
  description: string | null;
  due_at: string;
  source_type: string;
  source_url: string | null;
  source_citation: string | null;
  confidence: number | null;
  status: string;
  is_muted: boolean;
}

export interface SyncRun {
  id: number;
  connector: string;
  status: string;
  courses_synced: number;
  materials_synced: number;
  announcements_synced: number;
  deadlines_synced: number;
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface FocusItem {
  category: "urgent_deadline" | "upcoming_deadline" | "pending_confirmation" | "new_assignment" | string;
  title: string;
  course_shortname: string | null;
  detail: string;
  due_at: string | null;
  course_id: number | null;
}

export interface TodaysFocus {
  date_label: string;
  items: FocusItem[];
}

export interface DashboardData {
  courses: Course[];
  upcoming_deadlines: Deadline[];
  pending_deadlines: Deadline[];
  recent_announcements: Announcement[];
  recent_materials: Material[];
  flashcards_due_count: number;
  todays_focus: TodaysFocus | null;
  latest_sync: SyncRun | null;
}

export interface Flashcard {
  id: number;
  course_id: number;
  course_shortname: string | null;
  material_id: number | null;
  front_markdown: string;
  back_markdown: string;
  source_citation: string | null;
  due_at: string;
  reps: number;
  lapses: number;
  last_reviewed_at: string | null;
}

export interface PracticeProblem {
  prompt_markdown: string;
  difficulty: string;
  hint_1: string;
  hint_2: string;
  solution_markdown: string;
  source_citation: string;
}

export interface PracticeSheet {
  id: number;
  course_id: number;
  course_shortname: string | null;
  material_id: number | null;
  title: string;
  problems: PracticeProblem[];
  model_name: string;
  created_at: string;
}

export interface CourseFormulaSheet {
  id: number;
  course_id: number;
  content_markdown: string;
  source_materials_count: number;
  model_name: string;
  updated_at: string;
}

export interface EmailDraft {
  to_hint: string;
  subject: string;
  body: string;
}

export interface AssistantMessage {
  id: number;
  course_id: number | null;
  role: "user" | "assistant";
  mode: "qa" | "email_draft";
  content_markdown: string;
  email_draft: EmailDraft | null;
  citations: string[];
  model_name: string | null;
  created_at: string;
}

export interface StudentProfile {
  full_name: string | null;
  student_id: string | null;
  concordia_email: string | null;
  program: string | null;
  advisor_name: string | null;
  advisor_email: string | null;
  updated_at: string | null;
}

export interface NotificationSettings {
  discord_webhook_url: string | null;
  app_public_url: string;
  notify_new_assignments: boolean;
  notify_new_announcements: boolean;
  notify_deadline_24h: boolean;
  notify_morning_brief: boolean;
  auto_scan_announcements: boolean;
  morning_brief_hour: number;
  quiet_start_hour: number;
  quiet_end_hour: number;
  timezone: string;
  updated_at: string | null;
}

export interface NotificationLog {
  id: number;
  event_key: string;
  channel: string;
  title: string;
  status: string;
  error_message: string | null;
  sent_at: string;
}

export interface MaterialInsight {
  id: number;
  material_id: number;
  doc_type_classified: string;
  summary_markdown: string;
  key_topics: string[];
  assignment_prompt: string | null;
  extracted_deadlines_count: number;
  model_name: string;
  was_cached: boolean;
  updated_at: string;
}

export interface AssignmentPromptResponse {
  material_id: number;
  prompt_text: string;
  model_name: string;
  was_cached: boolean;
}

export interface CalendarSubscription {
  feed_path: string;
  classes_feed_path: string;
  token: string | null;
  has_token: boolean;
}

export interface ClassSession {
  id: number;
  course_code: string;
  course_title: string | null;
  section: string | null;
  component: string;
  day_of_week: number | null;
  start_time: string | null;
  end_time: string | null;
  location: string | null;
  term: string;
  start_date: string;
  end_date: string;
  excluded_dates: string[];
  timezone: string;
}

export interface CourseDetail {
  course: Course;
  materials: Material[];
  announcements: Announcement[];
  deadlines: Deadline[];
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getDashboard: () => request<DashboardData>("/api/v1/dashboard"),
  getCourseDetail: (id: number) => request<CourseDetail>(`/api/v1/courses/${id}`),
  syncMoodle: (downloadFiles = false) =>
    request<SyncRun>(`/api/v1/sync/moodle?download_files=${downloadFiles}`, { method: "POST" }),
  patchCourse: (
    id: number,
    body: { is_active?: boolean; muted_patterns?: string; study_mode?: "balanced" | "theory" | "math" }
  ) =>
    request<Course>(`/api/v1/courses/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  getMaterialInsight: (materialId: number) =>
    request<MaterialInsight>(`/api/v1/materials/${materialId}/insight`),
  analyzeMaterial: (materialId: number, force = false) =>
    request<MaterialInsight>(`/api/v1/materials/${materialId}/analyze?force=${force}`, {
      method: "POST",
    }),
  listFlashcards: (params?: { courseId?: number; dueOnly?: boolean }) => {
    const q = new URLSearchParams();
    if (params?.courseId) q.set("course_id", String(params.courseId));
    if (params?.dueOnly) q.set("due_only", "true");
    const suffix = q.toString() ? `?${q.toString()}` : "";
    return request<Flashcard[]>(`/api/v1/study/flashcards${suffix}`);
  },
  generateFlashcards: (materialId: number, count = 8) =>
    request<Flashcard[]>(`/api/v1/materials/${materialId}/flashcards/generate?count=${count}`, {
      method: "POST",
    }),
  reviewFlashcard: (cardId: number, rating: "again" | "hard" | "good" | "easy") =>
    request<Flashcard>(`/api/v1/study/flashcards/${cardId}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ rating }),
    }),
  deleteFlashcard: async (cardId: number) => {
    const res = await fetch(`${API_BASE}/api/v1/study/flashcards/${cardId}`, {
      method: "DELETE",
      credentials: "include",
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
  },
  deleteMaterialFlashcards: (materialId: number) =>
    request<{ deleted: number }>(`/api/v1/materials/${materialId}/flashcards`, { method: "DELETE" }),
  listPracticeSheets: (courseId?: number) => {
    const suffix = courseId ? `?course_id=${courseId}` : "";
    return request<PracticeSheet[]>(`/api/v1/study/practice-sheets${suffix}`);
  },
  generatePracticeSheet: (materialId: number, count = 5) =>
    request<PracticeSheet>(`/api/v1/materials/${materialId}/practice-sheet/generate?count=${count}`, {
      method: "POST",
    }),
  buildAssignmentPrompt: (materialId: number, force = false) =>
    request<AssignmentPromptResponse>(
      `/api/v1/materials/${materialId}/assignment-prompt?force=${force}`,
      { method: "POST" }
    ),
  getCalendarSubscription: () => request<CalendarSubscription>("/api/v1/calendar/subscription"),
  scanAnnouncements: (courseId?: number, force = false) => {
    const q = new URLSearchParams();
    if (courseId) q.set("course_id", String(courseId));
    if (force) q.set("force", "true");
    const suffix = q.toString() ? `?${q.toString()}` : "";
    return request<AnnouncementScanResponse>(`/api/v1/announcements/scan${suffix}`, {
      method: "POST",
    });
  },
  deletePracticeSheet: async (sheetId: number) => {
    const res = await fetch(`${API_BASE}/api/v1/study/practice-sheets/${sheetId}`, {
      method: "DELETE",
      credentials: "include",
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
  },
  getFormulaSheet: (courseId: number) =>
    request<CourseFormulaSheet>(`/api/v1/courses/${courseId}/formula-sheet`),
  compileFormulaSheet: (courseId: number) =>
    request<CourseFormulaSheet>(`/api/v1/courses/${courseId}/formula-sheet/generate`, {
      method: "POST",
    }),
  listAssistantMessages: (courseId?: number) => {
    const suffix = courseId ? `?course_id=${courseId}` : "";
    return request<AssistantMessage[]>(`/api/v1/assistant/messages${suffix}`);
  },
  askAssistant: (payload: { message: string; course_id: number | null; mode: "qa" | "email_draft" }) =>
    request<AssistantMessage>("/api/v1/assistant/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteAssistantMessage: async (messageId: number) => {
    const res = await fetch(`${API_BASE}/api/v1/assistant/messages/${messageId}`, {
      method: "DELETE",
      credentials: "include",
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
  },
  clearAssistantMessages: (courseId?: number) => {
    const suffix = courseId ? `?course_id=${courseId}` : "";
    return request<{ deleted: number }>(`/api/v1/assistant/messages${suffix}`, {
      method: "DELETE",
    });
  },
  getProfile: () => request<StudentProfile>("/api/v1/profile"),
  saveProfile: (payload: Omit<StudentProfile, "updated_at">) =>
    request<StudentProfile>("/api/v1/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getNotificationSettings: () => request<NotificationSettings>("/api/v1/notifications/settings"),
  saveNotificationSettings: (payload: Omit<NotificationSettings, "updated_at">) =>
    request<NotificationSettings>("/api/v1/notifications/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  sendTestNotification: () =>
    request<{ status: string }>("/api/v1/notifications/test", { method: "POST" }),
  listNotificationLogs: () => request<NotificationLog[]>("/api/v1/notifications/logs"),
  listScheduleSessions: (term?: string) => {
    const suffix = term ? `?term=${encodeURIComponent(term)}` : "";
    return request<ClassSession[]>(`/api/v1/schedule/sessions${suffix}`);
  },
  createScheduleSession: (payload: Omit<ClassSession, "id">) =>
    request<ClassSession>("/api/v1/schedule/sessions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  updateScheduleSession: (id: number, payload: { location?: string; section?: string }) =>
    request<ClassSession>(`/api/v1/schedule/sessions/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  deleteScheduleSession: async (id: number) => {
    const res = await fetch(`${API_BASE}/api/v1/schedule/sessions/${id}`, {
      method: "DELETE",
      credentials: "include",
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
  },
  importScheduleImage: async (file: File, term = "Winter 2027"): Promise<ClassSession[]> => {
    const form = new FormData();
    form.append("file", file);
    return request<ClassSession[]>(
      `/api/v1/schedule/import-image?term=${encodeURIComponent(term)}`,
      { method: "POST", body: form }
    );
  },
  getAuthStatus: () => request<{ auth_enabled: boolean; authenticated: boolean }>("/api/v1/auth/me"),
  login: (password: string) =>
    request<{ authenticated: boolean; auth_enabled: boolean }>("/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    }),
  logout: () => request<{ authenticated: boolean }>("/api/v1/auth/logout", { method: "POST" }),
  patchDeadline: (id: number, body: { status?: string; is_muted?: boolean }) =>
    request<Deadline>(`/api/v1/deadlines/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  createDeadline: (body: { course_id: number | null; title: string; due_at: string }) =>
    request<Deadline>("/api/v1/deadlines", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  uploadMaterial: async (courseId: number, file: File): Promise<Material> => {
    const form = new FormData();
    form.append("file", file);
    return request<Material>(`/api/v1/courses/${courseId}/materials/upload`, {
      method: "POST",
      body: form,
    });
  },
  materialDownloadUrl: (materialId: number) => `${API_BASE}/api/v1/materials/${materialId}/download`,
  downloadAllCourseMaterials: (courseId: number) =>
    request<{ downloaded: number; skipped: number; failed: number; total_bytes: number }>(
      `/api/v1/courses/${courseId}/materials/download-all`,
      { method: "POST" }
    ),
  calendarFeedUrl: () => `${API_BASE}/api/v1/calendar/feed.ics`,
};
