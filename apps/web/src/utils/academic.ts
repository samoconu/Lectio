import type { Course, Deadline } from "../api";

export interface ParsedCourseMeta {
  code: string;
  section: string | null;
  term: string;
  termSortKey: number;
}

const TERM_REGEX = /\((Winter|Summer|Fall)\s+(\d{4})\)/i;
const SEASON_ORDER: Record<string, number> = {
  winter: 1,
  summer: 2,
  fall: 3,
};

export function parseTermSortKey(term: string): number {
  const m = term.match(/(Winter|Summer|Fall)\s+(\d{4})/i);
  if (!m) return 0;
  const season = SEASON_ORDER[m[1].toLowerCase()] ?? 0;
  const year = Number(m[2]);
  return year * 10 + season;
}

export function parseCourseMeta(course: Course): ParsedCourseMeta {
  const termMatch = course.fullname.match(TERM_REGEX);
  const term =
    course.term ||
    (termMatch ? `${termMatch[1][0].toUpperCase()}${termMatch[1].slice(1).toLowerCase()} ${termMatch[2]}` : "Other");

  const codeMatch = course.fullname.match(/^([A-Z]{3,4})\s+(\d{3,4})/i);
  const isLab = /\bLAB\b/i.test(course.fullname) || /^LAB-/i.test(course.shortname);

  let code = course.shortname;
  if (codeMatch) {
    code = `${codeMatch[1].toUpperCase()} ${codeMatch[2]}${isLab ? " LAB" : ""}`;
  }

  let section: string | null = null;
  const secMatch = course.fullname.match(/^[A-Z]{3,4}\s+\d{3,4}\s+([A-Z0-9,]+)\s+/i);
  if (secMatch) {
    section = `Sec ${secMatch[1].toUpperCase()}`;
  }

  return {
    code,
    section,
    term,
    termSortKey: parseTermSortKey(term),
  };
}

export function formatShortCode(shortname: string | null): string | null {
  if (!shortname) return null;
  const lab = /^LAB-/i.test(shortname);
  const m = shortname.match(/([A-Z]{3,4})-(\d{3,4})/i);
  if (!m) return shortname;
  return `${m[1].toUpperCase()} ${m[2]}${lab ? " LAB" : ""}`;
}

export function getSortedTerms(courses: Course[]): string[] {
  const map = new Map<string, number>();
  for (const c of courses) {
    const meta = parseCourseMeta(c);
    if (!map.has(meta.term)) {
      map.set(meta.term, meta.termSortKey);
    }
  }
  return Array.from(map.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([term]) => term);
}

/**
 * Deterministic, restrained Apple/Porsche-calibrated course color palette.
 * Same course code always maps to the same tasteful accent across the entire app.
 */
const COURSE_PALETTE = [
  { hex: "#2563EB", soft: "#EFF6FF" }, // Cobalt
  { hex: "#15803D", soft: "#F0FDF4" }, // British Racing Green
  { hex: "#C82829", soft: "#FEF2F2" }, // Guards Red
  { hex: "#B45309", soft: "#FFFBEB" }, // Signal Ochre
  { hex: "#4F46E5", soft: "#EEF2FF" }, // Slate Indigo
  { hex: "#0F766E", soft: "#F0FDFA" }, // Alpine Teal
];

export function getCourseColor(key: string | null | undefined): { hex: string; soft: string } {
  if (!key) return { hex: "#6E6E73", soft: "#F2F2F5" };
  const normalized = formatShortCode(key) || key;
  let hash = 0;
  for (let i = 0; i < normalized.length; i++) {
    hash = (hash * 31 + normalized.charCodeAt(i)) >>> 0;
  }
  return COURSE_PALETTE[hash % COURSE_PALETTE.length];
}

export interface FileBadgeInfo {
  label: string;
  tone: "pdf" | "ppt" | "doc" | "zip" | "img" | "default";
}

export function getFileBadge(filename: string, mimeType?: string | null): FileBadgeInfo {
  const ext = filename.split(".").pop()?.toLowerCase() || "";
  const mime = (mimeType || "").toLowerCase();
  if (ext === "pdf" || mime.includes("pdf")) return { label: "PDF", tone: "pdf" };
  if (["ppt", "pptx", "key"].includes(ext) || mime.includes("presentation"))
    return { label: "PPT", tone: "ppt" };
  if (["doc", "docx", "rtf", "txt", "md"].includes(ext) || mime.includes("word"))
    return { label: "DOC", tone: "doc" };
  if (["zip", "tar", "gz", "rar", "7z"].includes(ext)) return { label: "ZIP", tone: "zip" };
  if (["png", "jpg", "jpeg", "webp", "svg"].includes(ext) || mime.startsWith("image/"))
    return { label: "IMG", tone: "img" };
  if (["c", "cpp", "h", "py", "java", "ts", "tsx", "js", "sql", "sh"].includes(ext))
    return { label: ext.toUpperCase().slice(0, 3), tone: "doc" };
  return { label: ext ? ext.toUpperCase().slice(0, 4) : "FILE", tone: "default" };
}

export interface TimelineDay {
  dateKey: string;
  weekday: string;
  dayNum: number;
  monthShort: string;
  isToday: boolean;
  isWeekend: boolean;
  deadlines: Deadline[];
}

export function buildFourteenDayHorizon(deadlines: Deadline[]): TimelineDay[] {
  const today = new Date();
  today.setHours(0, 0, 0, 0);

  const byKey = new Map<string, Deadline[]>();
  for (const d of deadlines) {
    const dt = new Date(d.due_at);
    const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
    const arr = byKey.get(key) || [];
    arr.push(d);
    byKey.set(key, arr);
  }

  const days: TimelineDay[] = [];
  for (let i = 0; i < 14; i++) {
    const dt = new Date(today);
    dt.setDate(today.getDate() + i);
    const key = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
    const dow = dt.getDay();
    days.push({
      dateKey: key,
      weekday: dt.toLocaleDateString(undefined, { weekday: "short" }).slice(0, 3),
      dayNum: dt.getDate(),
      monthShort: dt.toLocaleDateString(undefined, { month: "short" }),
      isToday: i === 0,
      isWeekend: dow === 0 || dow === 6,
      deadlines: byKey.get(key) || [],
    });
  }
  return days;
}

export type UrgencyLevel = "overdue" | "urgent" | "soon" | "normal";

export function getDeadlineCountdown(iso: string): { label: string; urgency: UrgencyLevel } {
  const diffMs = new Date(iso).getTime() - Date.now();
  const diffHours = diffMs / (1000 * 60 * 60);

  if (diffHours < 0) {
    const pastHours = Math.abs(diffHours);
    if (pastHours < 24) return { label: `-${Math.round(pastHours)}h`, urgency: "overdue" };
    return { label: `-${Math.round(pastHours / 24)}d`, urgency: "overdue" };
  }
  if (diffHours < 1) {
    return { label: `${Math.max(1, Math.round(diffMs / 60000))}m`, urgency: "urgent" };
  }
  if (diffHours < 24) {
    return { label: `${Math.round(diffHours)}h`, urgency: "urgent" };
  }
  const days = Math.ceil(diffHours / 24);
  if (days <= 3) {
    return { label: `${days}d`, urgency: "soon" };
  }
  return { label: `${days}d`, urgency: "normal" };
}

export function formatTimestamp(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatRelativeTime(iso: string): string {
  const diffMs = Date.now() - new Date(iso).getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "Just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days}d ago`;
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function formatBytes(bytes: number | null): string {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
