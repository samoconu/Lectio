import { useMemo, useRef, useState } from "react";
import { api, CourseDetail, CourseFormulaSheet, Material, MaterialInsight } from "../api";
import {
  formatBytes,
  formatRelativeTime,
  formatTimestamp,
  getCourseColor,
  getDeadlineCountdown,
  getFileBadge,
  parseCourseMeta,
} from "../utils/academic";
import { IconArrowLeft, IconDownload, IconSearch, IconUpload } from "./Icons";
import { InsightDrawer } from "./InsightDrawer";
import { MarkdownMath } from "./MarkdownMath";

interface CourseDetailViewProps {
  detail: CourseDetail;
  onBack: () => void;
  onUploadMaterial: (file: File) => Promise<void>;
  onSaveMutePatterns: (patterns: string) => Promise<void>;
  onChangeStudyMode: (mode: "balanced" | "theory" | "math") => Promise<void>;
  onPatchDeadline: (id: number, patch: { status?: string; is_muted?: boolean }) => Promise<void>;
  onMaterialAnalyzed: () => Promise<void>;
}

export function CourseDetailView({
  detail,
  onBack,
  onUploadMaterial,
  onSaveMutePatterns,
  onChangeStudyMode,
  onPatchDeadline,
  onMaterialAnalyzed,
}: CourseDetailViewProps) {
  const meta = parseCourseMeta(detail.course);
  const courseColor = getCourseColor(detail.course.shortname);
  const [filterQuery, setFilterQuery] = useState("");
  const [sortMode, setSortMode] = useState<"newest" | "oldest" | "section">("newest");
  const [muteDraft, setMuteDraft] = useState(detail.course.muted_patterns || "");
  const [savedNotice, setSavedNotice] = useState(false);

  // Insight drawer state
  const [activeMaterial, setActiveMaterial] = useState<Material | null>(null);
  const [activeInsight, setActiveInsight] = useState<MaterialInsight | null>(null);
  const [insightLoading, setInsightLoading] = useState(false);
  const [insightError, setInsightError] = useState<string | null>(null);
  const [studyActionBusy, setStudyActionBusy] = useState<string | null>(null);
  const [studyActionNote, setStudyActionNote] = useState<string | null>(null);

  // Course Formula Sheet drawer state
  const [formulaOpen, setFormulaOpen] = useState(false);
  const [formulaSheet, setFormulaSheet] = useState<CourseFormulaSheet | null>(null);
  const [formulaLoading, setFormulaLoading] = useState(false);
  const [formulaError, setFormulaError] = useState<string | null>(null);

  // Batch download & analyze state
  const [batchDownloading, setBatchDownloading] = useState(false);
  const [batchAnalyzing, setBatchAnalyzing] = useState(false);
  const [batchStatus, setBatchStatus] = useState<string | null>(null);
  const cancelBatchRef = useRef(false);

  const storageStats = useMemo(() => {
    const analyzableExts = new Set(["pdf", "pptx", "ppt", "docx", "txt", "md"]);
    let totalBytes = 0;
    let uncachedBytes = 0;
    let uncachedCount = 0;
    const unanalyzed: Material[] = [];

    for (const m of detail.materials) {
      const sz = m.file_size || 0;
      totalBytes += sz;
      if (!m.storage_key && m.source_url) {
        uncachedCount += 1;
        uncachedBytes += sz;
      }
      const ext = m.filename.split(".").pop()?.toLowerCase() || "";
      if ((!m.has_insight || m.is_stale) && analyzableExts.has(ext)) {
        unanalyzed.push(m);
      }
    }
    return { totalBytes, uncachedBytes, uncachedCount, unanalyzed };
  }, [detail.materials]);

  async function handleDownloadAll() {
    setBatchDownloading(true);
    setBatchStatus("Downloading all uncached course files from Moodle…");
    try {
      const res = await api.downloadAllCourseMaterials(detail.course.id);
      const mb = formatBytes(res.total_bytes) || "0 B";
      setBatchStatus(
        `Downloaded ${res.downloaded} file(s) (${mb})${res.failed ? ` · ${res.failed} failed` : ""}.`
      );
      await onMaterialAnalyzed();
    } catch (err) {
      setBatchStatus(err instanceof Error ? err.message : "Batch download failed");
    } finally {
      setBatchDownloading(false);
    }
  }

  async function handleAnalyzeAll() {
    const queue = storageStats.unanalyzed;
    if (queue.length === 0) return;
    cancelBatchRef.current = false;
    setBatchAnalyzing(true);
    let done = 0;
    let failed = 0;

    for (let i = 0; i < queue.length; i++) {
      if (cancelBatchRef.current) {
        setBatchStatus(`Stopped after ${done}/${queue.length} file(s).`);
        break;
      }
      const mat = queue[i];
      setBatchStatus(`Analyzing ${i + 1}/${queue.length}: ${mat.filename}…`);
      try {
        await api.analyzeMaterial(mat.id, mat.is_stale);
        done += 1;
      } catch (err) {
        failed += 1;
        const msg = err instanceof Error ? err.message : "";
        if (msg.includes("429") || msg.toLowerCase().includes("rate limit")) {
          setBatchStatus(`Paused at ${done}/${queue.length}: Gemini Free Tier rate limit reached. Resume later.`);
          break;
        }
      }
      // Gentle pause to respect Free Tier RPM limits
      if (i < queue.length - 1 && !cancelBatchRef.current) {
        await new Promise((r) => setTimeout(r, 1500));
      }
    }

    if (!cancelBatchRef.current && failed === 0) {
      setBatchStatus(`Analyzed ${done} file(s). Check Overview for any extracted deadlines.`);
    }
    await onMaterialAnalyzed();
    setBatchAnalyzing(false);
  }

  async function openMaterialInsight(material: Material, force = false) {
    setActiveMaterial(material);
    setInsightError(null);
    setStudyActionNote(null);
    setInsightLoading(true);
    try {
      const result =
        !force && material.has_insight
          ? await api.getMaterialInsight(material.id)
          : await api.analyzeMaterial(material.id, force);
      setActiveInsight(result);
      await onMaterialAnalyzed();
    } catch (err) {
      setInsightError(err instanceof Error ? err.message : "Failed to analyze material");
    } finally {
      setInsightLoading(false);
    }
  }

  async function handleGenerateFlashcards() {
    if (!activeMaterial) return;
    setStudyActionBusy("flashcards");
    setStudyActionNote(null);
    setInsightError(null);
    try {
      const cards = await api.generateFlashcards(activeMaterial.id, 8);
      setStudyActionNote(`Created ${cards.length} FSRS flashcards (open Study tab).`);
      await onMaterialAnalyzed();
    } catch (err) {
      setInsightError(err instanceof Error ? err.message : "Flashcard generation failed");
    } finally {
      setStudyActionBusy(null);
    }
  }

  async function handleGeneratePracticeSheet() {
    if (!activeMaterial) return;
    setStudyActionBusy("practice");
    setStudyActionNote(null);
    setInsightError(null);
    try {
      const sheet = await api.generatePracticeSheet(activeMaterial.id, 5);
      setStudyActionNote(`Created "${sheet.title}" (${sheet.problems.length} problems in Study tab).`);
      await onMaterialAnalyzed();
    } catch (err) {
      setInsightError(err instanceof Error ? err.message : "Practice sheet generation failed");
    } finally {
      setStudyActionBusy(null);
    }
  }

  async function handleBuildAssignmentPrompt(force = false) {
    if (!activeMaterial) return;
    setStudyActionBusy("prompt");
    setStudyActionNote(null);
    setInsightError(null);
    try {
      const res = await api.buildAssignmentPrompt(activeMaterial.id, force);
      setActiveInsight((prev) =>
        prev ? { ...prev, assignment_prompt: res.prompt_text } : prev
      );
      setStudyActionNote(
        res.was_cached ? "Loaded cached study prompt (0 tokens)." : "Study prompt ready to copy."
      );
      await onMaterialAnalyzed();
    } catch (err) {
      setInsightError(err instanceof Error ? err.message : "Failed to build study prompt");
    } finally {
      setStudyActionBusy(null);
    }
  }

  async function openFormulaSheet(recompile = false) {
    setFormulaOpen(true);
    setFormulaError(null);
    setFormulaLoading(true);
    try {
      if (recompile) {
        const sheet = await api.compileFormulaSheet(detail.course.id);
        setFormulaSheet(sheet);
      } else {
        try {
          const sheet = await api.getFormulaSheet(detail.course.id);
          setFormulaSheet(sheet);
        } catch {
          const sheet = await api.compileFormulaSheet(detail.course.id);
          setFormulaSheet(sheet);
        }
      }
    } catch (err) {
      setFormulaError(err instanceof Error ? err.message : "Could not compile formula sheet");
    } finally {
      setFormulaLoading(false);
    }
  }

  const filteredMaterials = useMemo(() => {
    const q = filterQuery.trim().toLowerCase();
    const list = q
      ? detail.materials.filter(
          (m) =>
            m.filename.toLowerCase().includes(q) ||
            (m.section_name || "").toLowerCase().includes(q) ||
            m.doc_type.toLowerCase().includes(q)
        )
      : [...detail.materials];

    const getTime = (m: Material) =>
      new Date(m.remote_modified_at || m.updated_at).getTime();

    list.sort((a, b) => {
      const diff = getTime(a) - getTime(b);
      if (diff !== 0) return sortMode === "oldest" ? diff : -diff;
      return sortMode === "oldest" ? a.id - b.id : b.id - a.id;
    });
    return list;
  }, [detail.materials, filterQuery, sortMode]);

  const groupedMaterials = useMemo(() => {
    const groups = new Map<string, Material[]>();
    for (const m of filteredMaterials) {
      const section = m.section_name || "General";
      const list = groups.get(section) || [];
      list.push(m);
      groups.set(section, list);
    }
    return Array.from(groups.entries()).sort(([a], [b]) =>
      a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" })
    );
  }, [filteredMaterials]);

  async function handleSaveMute() {
    await onSaveMutePatterns(muteDraft);
    setSavedNotice(true);
    setTimeout(() => setSavedNotice(false), 2000);
  }

  return (
    <div>
      <div className="detail-header">
        <div>
          <button className="btn btn-ghost" style={{ paddingLeft: 0 }} onClick={onBack}>
            <IconArrowLeft size={14} />
            <span>Overview</span>
          </button>
          <h1 className="detail-title" style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span
              className="course-dot"
              style={{ backgroundColor: courseColor.hex, width: 10, height: 10 }}
            />
            <span className="mono">{meta.code}</span>
            {meta.section ? <span style={{ color: "var(--ink-tertiary)", fontWeight: 400 }}>· {meta.section}</span> : null}
          </h1>
          <div className="detail-sub">
            {detail.course.fullname} · {meta.term}
          </div>
        </div>

        <label className="btn btn-primary">
          <IconUpload size={14} />
          <span>Upload Material</span>
          <input
            type="file"
            style={{ display: "none" }}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void onUploadMaterial(f);
            }}
          />
        </label>
      </div>

      <div className="workspace-grid">
        <div className="workspace-col">
          <section className="panel">
            <div className="panel-header">
              <h2 className="panel-title">
                <span>Course Materials</span>
                <span className="panel-count tabular">{detail.materials.length}</span>
              </h2>
              <div className="semester-tabs" role="tablist" aria-label="Sort course materials">
                <button
                  role="tab"
                  aria-selected={sortMode === "newest"}
                  className={`semester-tab ${sortMode === "newest" ? "active" : ""}`}
                  onClick={() => setSortMode("newest")}
                >
                  Newest
                </button>
                <button
                  role="tab"
                  aria-selected={sortMode === "oldest"}
                  className={`semester-tab ${sortMode === "oldest" ? "active" : ""}`}
                  onClick={() => setSortMode("oldest")}
                >
                  Oldest
                </button>
                <button
                  role="tab"
                  aria-selected={sortMode === "section"}
                  className={`semester-tab ${sortMode === "section" ? "active" : ""}`}
                  onClick={() => setSortMode("section")}
                >
                  By Section
                </button>
              </div>
            </div>

            {detail.materials.length > 0 && (
              <>
                <div className="batch-bar">
                  <div className="row-meta tabular" style={{ margin: 0 }}>
                    Total: <strong>{formatBytes(storageStats.totalBytes) || "0 B"}</strong>
                    {storageStats.uncachedCount > 0
                      ? ` · ${formatBytes(storageStats.uncachedBytes) || "unknown"} needed for ${storageStats.uncachedCount} uncached file(s)`
                      : " · All files cached locally"}
                  </div>
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    <button
                      className="btn btn-sm"
                      disabled={batchDownloading || batchAnalyzing || storageStats.uncachedCount === 0}
                      onClick={() => void handleDownloadAll()}
                    >
                      {batchDownloading
                        ? "Downloading…"
                        : storageStats.uncachedCount === 0
                          ? "All Downloaded"
                          : `Download All (${formatBytes(storageStats.uncachedBytes) || storageStats.uncachedCount})`}
                    </button>
                    {batchAnalyzing ? (
                      <button
                        className="btn btn-sm"
                        style={{ color: "var(--signal-red)", borderColor: "var(--signal-red-border)" }}
                        onClick={() => {
                          cancelBatchRef.current = true;
                        }}
                      >
                        Stop
                      </button>
                    ) : (
                      <button
                        className="btn btn-sm btn-primary"
                        disabled={batchDownloading || storageStats.unanalyzed.length === 0}
                        onClick={() => void handleAnalyzeAll()}
                      >
                        {storageStats.unanalyzed.length === 0
                          ? "All Analyzed"
                          : `Analyze All (${storageStats.unanalyzed.length})`}
                      </button>
                    )}
                  </div>
                </div>
                {batchStatus && (
                  <div className="batch-status-line tabular">{batchStatus}</div>
                )}
                <div className="filter-bar">
                  <div className="input-with-icon">
                    <IconSearch size={14} />
                    <input
                      className="input"
                      placeholder="Filter by filename, section, or type…"
                      value={filterQuery}
                      onChange={(e) => setFilterQuery(e.target.value)}
                    />
                  </div>
                </div>
              </>
            )}

            {filteredMaterials.length === 0 ? (
              <div className="empty-state">
                {detail.materials.length === 0
                  ? "No materials indexed yet. Sync Moodle or upload a file."
                  : "No materials match your filter."}
              </div>
            ) : sortMode === "section" ? (
              groupedMaterials.map(([section, items]) => (
                <div key={section}>
                  <div className="section-group-label">
                    {section} ({items.length})
                  </div>
                  <div className="row-list">
                    {items.map((m) => {
                      const size = formatBytes(m.file_size);
                      const badge = getFileBadge(m.filename, m.mime_type);
                      return (
                        <div key={m.id} className="row-item">
                          <div className="file-row-left">
                            <span className={`file-badge tone-${badge.tone}`}>{badge.label}</span>
                            <div className="row-main">
                              <div className="row-title">{m.filename}</div>
                              <div className="row-meta tabular">
                                {size || "Remote file"}
                                {m.remote_modified_at
                                  ? ` · Published ${formatTimestamp(m.remote_modified_at)}`
                                  : ` · Added ${formatRelativeTime(m.updated_at)}`}
                              </div>
                            </div>
                          </div>
                          <div className="row-right">
                            {m.is_stale && <span className="stale-badge">Updated</span>}
                            {m.doc_type !== "unclassified" && (
                              <span className="doc-tag">{m.doc_type}</span>
                            )}
                            <button
                              className="btn btn-sm"
                              onClick={() => void openMaterialInsight(m, false)}
                            >
                              {m.has_insight && <span className="status-dot ok" />}
                              <span>{m.has_insight ? "Summary" : "Analyze"}</span>
                            </button>
                            <a className="btn btn-sm" href={api.materialDownloadUrl(m.id)}>
                              <IconDownload size={13} />
                              <span>Get</span>
                            </a>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))
            ) : (
              <div className="row-list">
                {filteredMaterials.map((m) => {
                  const size = formatBytes(m.file_size);
                  const badge = getFileBadge(m.filename, m.mime_type);
                  return (
                    <div key={m.id} className="row-item">
                      <div className="file-row-left">
                        <span className={`file-badge tone-${badge.tone}`}>{badge.label}</span>
                        <div className="row-main">
                          <div className="row-title">{m.filename}</div>
                          <div className="row-meta tabular">
                            {m.section_name || "General"}
                            {size ? ` · ${size}` : ""}
                            {m.remote_modified_at
                              ? ` · Published ${formatTimestamp(m.remote_modified_at)}`
                              : ` · Added ${formatRelativeTime(m.updated_at)}`}
                          </div>
                        </div>
                      </div>
                      <div className="row-right">
                        {m.is_stale && <span className="stale-badge">Updated</span>}
                        {m.doc_type !== "unclassified" && (
                          <span className="doc-tag">{m.doc_type}</span>
                        )}
                        <button
                          className="btn btn-sm"
                          onClick={() => void openMaterialInsight(m, false)}
                        >
                          {m.has_insight && <span className="status-dot ok" />}
                          <span>{m.has_insight ? "Summary" : "Analyze"}</span>
                        </button>
                        <a className="btn btn-sm" href={api.materialDownloadUrl(m.id)}>
                          <IconDownload size={13} />
                          <span>Get</span>
                        </a>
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
              <h2 className="panel-title">
                <span>Deadlines</span>
                <span className="panel-count tabular">{detail.deadlines.length}</span>
              </h2>
            </div>
            {detail.deadlines.length === 0 ? (
              <div className="empty-state">No deadlines recorded for this course.</div>
            ) : (
              <div className="row-list">
                {detail.deadlines.map((d) => {
                  const { label, urgency } = getDeadlineCountdown(d.due_at);
                  return (
                    <div
                      key={d.id}
                      className={`row-item ${d.is_muted ? "muted-row" : `urgency-${urgency}`}`}
                    >
                      <div className="row-main">
                        <div className="row-title">{d.title}</div>
                        <div className="row-meta tabular">
                          {formatTimestamp(d.due_at)} · {d.source_type.replace("_", " ")}
                        </div>
                      </div>
                      <div className="row-right">
                        {!d.is_muted && (
                          <span className={`countdown tabular ${urgency}`}>{label}</span>
                        )}
                        <button
                          className="btn btn-ghost"
                          onClick={() => void onPatchDeadline(d.id, { is_muted: !d.is_muted })}
                        >
                          {d.is_muted ? "Unmute" : "Mute"}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </section>

          <section className="panel">
            <div className="panel-header">
              <h2 className="panel-title">
                <span>Announcements</span>
                <span className="panel-count tabular">{detail.announcements.length}</span>
              </h2>
            </div>
            {detail.announcements.length === 0 ? (
              <div className="empty-state">No announcements for this course.</div>
            ) : (
              <div className="row-list">
                {detail.announcements.slice(0, 6).map((a) => (
                  <div key={a.id} className="row-item">
                    <div className="row-main">
                      <div className="row-title">{a.title}</div>
                      <div className="row-meta tabular">
                        {a.author ? `${a.author} · ` : ""}
                        {formatRelativeTime(a.posted_at)}
                      </div>
                      <div className="row-excerpt">
                        {a.body_text.length > 160 ? `${a.body_text.slice(0, 157)}…` : a.body_text}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="panel">
            <div className="panel-header">
              <h2 className="panel-title">Study Mode</h2>
            </div>
            <div className="panel-body">
              <div className="row-meta" style={{ marginTop: 0, marginBottom: 10 }}>
                Tailors AI summaries and future study tools to this course.
              </div>
              <div className="semester-tabs" role="tablist" aria-label="Course study mode">
                {(
                  [
                    ["balanced", "Balanced"],
                    ["theory", "Theory"],
                    ["math", "Math / Problems"],
                  ] as const
                ).map(([mode, label]) => (
                  <button
                    key={mode}
                    role="tab"
                    aria-selected={detail.course.study_mode === mode}
                    className={`semester-tab ${detail.course.study_mode === mode ? "active" : ""}`}
                    onClick={() => void onChangeStudyMode(mode)}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
          </section>

          <section className="panel">
            <div className="panel-header">
              <h2 className="panel-title">Course Formula Sheet</h2>
            </div>
            <div className="panel-body">
              <div className="row-meta" style={{ marginTop: 0, marginBottom: 10 }}>
                Synthesizes all analyzed lectures in {meta.code} into one KaTeX exam cheat sheet.
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button className="btn btn-primary btn-sm" onClick={() => void openFormulaSheet(false)}>
                  Open Formula Sheet
                </button>
                <button className="btn btn-sm" onClick={() => void openFormulaSheet(true)}>
                  Recompile
                </button>
              </div>
            </div>
          </section>

          <section className="panel">
            <div className="panel-header">
              <h2 className="panel-title">Section Mute Filter</h2>
            </div>
            <div className="panel-body">
              <div className="row-meta" style={{ marginTop: 0, marginBottom: 10 }}>
                One keyword per line. Matching deadlines (e.g. other lab sections) are auto-muted on sync.
              </div>
              <textarea
                className="textarea"
                rows={3}
                value={muteDraft}
                onChange={(e) => setMuteDraft(e.target.value)}
                placeholder={"Tuesday\nWednesday"}
              />
              <div style={{ marginTop: 10, display: "flex", alignItems: "center", gap: 10 }}>
                <button className="btn btn-primary btn-sm" onClick={() => void handleSaveMute()}>
                  Save Filter
                </button>
                {savedNotice && <span className="row-meta">Saved</span>}
              </div>
            </div>
          </section>
        </div>
      </div>

      {activeMaterial && (
        <InsightDrawer
          material={activeMaterial}
          insight={activeInsight}
          loading={insightLoading}
          error={insightError}
          studyActionBusy={studyActionBusy}
          studyActionNote={studyActionNote}
          onClose={() => {
            setActiveMaterial(null);
            setActiveInsight(null);
            setInsightError(null);
            setStudyActionNote(null);
          }}
          onReanalyze={() => void openMaterialInsight(activeMaterial, true)}
          onGenerateFlashcards={() => void handleGenerateFlashcards()}
          onGeneratePracticeSheet={() => void handleGeneratePracticeSheet()}
          onBuildAssignmentPrompt={(force) => void handleBuildAssignmentPrompt(force)}
        />
      )}

      {formulaOpen && (
        <div className="drawer-overlay" onClick={() => setFormulaOpen(false)} role="dialog" aria-modal="true">
          <div className="insight-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="insight-drawer-head">
              <div>
                <div className="mission-kicker" style={{ marginBottom: 2 }}>
                  {meta.code} · Master Reference
                </div>
                <h2 className="insight-title">Course Formula & Conditions Sheet</h2>
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  className="btn btn-sm"
                  disabled={formulaLoading}
                  onClick={() => void openFormulaSheet(true)}
                >
                  Recompile
                </button>
                <button className="btn btn-sm" onClick={() => setFormulaOpen(false)}>
                  Close
                </button>
              </div>
            </div>
            <div className="insight-drawer-body">
              {formulaLoading && (
                <div className="empty-state">Compiling formulas and theorems from analyzed lectures…</div>
              )}
              {formulaError && <div className="alert-bar">{formulaError}</div>}
              {!formulaLoading && formulaSheet && (
                <>
                  <div className="insight-meta-bar tabular">
                    <span>Sources: {formulaSheet.source_materials_count} analyzed file(s)</span>
                    <span>·</span>
                    <span>Model: {formulaSheet.model_name}</span>
                    <span>·</span>
                    <span>Updated {formatRelativeTime(formulaSheet.updated_at)}</span>
                  </div>
                  <MarkdownMath content={formulaSheet.content_markdown} />
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
