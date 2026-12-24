import { FormEvent, useEffect, useState } from "react";
import { api, AssistantMessage, Course } from "../api";
import { formatRelativeTime, parseCourseMeta } from "../utils/academic";
import { IconArrowUpRight, IconMail } from "./Icons";
import { MarkdownMath } from "./MarkdownMath";

interface AssistantViewProps {
  courses: Course[];
}

const QA_STARTERS = [
  "What deadlines do I have coming up in the next 7 days?",
  "Summarize the main formulas and key concepts from my analyzed lectures.",
  "Are there any recent announcements I should act on?",
];

const EMAIL_STARTERS = [
  "Draft an email to my Concordia academic advisor asking about next semester's course prerequisites.",
  "Draft a concise email to my professor asking to clarify an upcoming assignment requirement.",
];

export function AssistantView({ courses }: AssistantViewProps) {
  const [mode, setMode] = useState<"qa" | "email_draft">("qa");
  const [courseFilter, setCourseFilter] = useState<string>("");
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const selectedCourseId = courseFilter ? Number(courseFilter) : undefined;

  async function loadMessages() {
    try {
      setError(null);
      const data = await api.listAssistantMessages(selectedCourseId);
      setMessages(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversation");
    }
  }

  useEffect(() => {
    void loadMessages();
  }, [courseFilter]);

  async function sendPrompt(text: string) {
    const clean = text.trim();
    if (!clean || sending) return;
    setSending(true);
    setError(null);
    setInput("");
    try {
      await api.askAssistant({
        message: clean,
        course_id: selectedCourseId ?? null,
        mode,
      });
      await loadMessages();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assistant request failed");
      setInput(clean);
    } finally {
      setSending(false);
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    await sendPrompt(input);
  }

  async function handleClear() {
    try {
      setError(null);
      await api.clearAssistantMessages(selectedCourseId);
      setMessages([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not clear thread");
    }
  }

  async function handleDeleteMessage(messageId: number) {
    try {
      setError(null);
      await api.deleteAssistantMessage(messageId);
      setMessages((prev) => prev.filter((m) => m.id !== messageId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete message");
    }
  }

  function handleCopyEmail(msg: AssistantMessage) {
    if (!msg.email_draft) return;
    const text = `Subject: ${msg.email_draft.subject}\n\n${msg.email_draft.body}`;
    void navigator.clipboard.writeText(text);
    setCopiedId(msg.id);
    setTimeout(() => setCopiedId(null), 2000);
  }

  const starters = mode === "email_draft" ? EMAIL_STARTERS : QA_STARTERS;

  return (
    <div className="workspace-col">
      <div className="section-bar">
        <div className="semester-tabs" role="tablist" aria-label="Assistant mode">
          <button
            role="tab"
            aria-selected={mode === "qa"}
            className={`semester-tab ${mode === "qa" ? "active" : ""}`}
            onClick={() => setMode("qa")}
          >
            Ask Course Docs
          </button>
          <button
            role="tab"
            aria-selected={mode === "email_draft"}
            className={`semester-tab ${mode === "email_draft" ? "active" : ""}`}
            onClick={() => setMode("email_draft")}
          >
            Draft Email
          </button>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <select
            className="input"
            style={{ width: 210 }}
            value={courseFilter}
            onChange={(e) => setCourseFilter(e.target.value)}
          >
            <option value="">All active courses</option>
            {courses.map((c) => (
              <option key={c.id} value={c.id}>
                {parseCourseMeta(c).code}
              </option>
            ))}
          </select>
          {messages.length > 0 && (
            <button className="btn btn-sm" onClick={() => void handleClear()}>
              New Thread
            </button>
          )}
        </div>
      </div>

      {error && <div className="alert-bar">{error}</div>}

      <section className="panel assistant-shell">
        <div className="chat-stream">
          {messages.length === 0 ? (
            <div className="assistant-empty">
              <div className="mission-kicker">
                {mode === "email_draft" ? "Human-in-the-loop Email Drafter" : "Grounded Academic Q&A"}
              </div>
              <p className="row-meta" style={{ maxWidth: 520, margin: "4px 0 16px" }}>
                {mode === "email_draft"
                  ? "Lectio drafts concise Concordia emails using your real course codes and dates. You always review and send from your own Outlook inbox."
                  : "Answers are grounded strictly in your synced courses, deadlines, announcements, and analyzed lecture summaries."}
              </p>
              <div className="starter-grid">
                {starters.map((s) => (
                  <button
                    key={s}
                    className="starter-btn"
                    disabled={sending}
                    onClick={() => void sendPrompt(s)}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) => (
              <div key={m.id} className={`chat-row chat-${m.role}`}>
                <div className="chat-meta tabular">
                  <span className="mono" style={{ fontWeight: 600 }}>
                    {m.role === "user" ? "YOU" : "LECTIO"}
                  </span>
                  <span>·</span>
                  <span>{formatRelativeTime(m.created_at)}</span>
                  {m.model_name && (
                    <>
                      <span>·</span>
                      <span>{m.model_name}</span>
                    </>
                  )}
                  <button
                    className="btn btn-ghost"
                    style={{ marginLeft: "auto", height: 22, padding: "0 6px", fontSize: 11 }}
                    onClick={() => void handleDeleteMessage(m.id)}
                  >
                    Delete
                  </button>
                </div>

                <div className="chat-body">
                  <MarkdownMath content={m.content_markdown} />
                </div>

                {m.email_draft && (
                  <div className="email-card">
                    <div className="email-card-head">
                      <span style={{ display: "inline-flex", alignItems: "center", gap: 6, fontWeight: 600 }}>
                        <IconMail size={14} />
                        <span>Email Preview (Review Before Sending)</span>
                      </span>
                      <div style={{ display: "flex", gap: 6 }}>
                        <button className="btn btn-sm" onClick={() => handleCopyEmail(m)}>
                          {copiedId === m.id ? "Copied" : "Copy"}
                        </button>
                        <a
                          className="btn btn-sm btn-primary"
                          href={`mailto:?subject=${encodeURIComponent(m.email_draft.subject)}&body=${encodeURIComponent(m.email_draft.body)}`}
                        >
                          <span>Open in Outlook</span>
                          <IconArrowUpRight size={12} />
                        </a>
                      </div>
                    </div>
                    <div className="email-field">
                      <span className="email-field-label">To</span>
                      <span>{m.email_draft.to_hint}</span>
                    </div>
                    <div className="email-field">
                      <span className="email-field-label">Subject</span>
                      <span style={{ fontWeight: 500 }}>{m.email_draft.subject}</span>
                    </div>
                    <pre className="email-body-pre">{m.email_draft.body}</pre>
                  </div>
                )}

                {m.citations.length > 0 && (
                  <div className="topic-list" style={{ marginTop: 10, marginBottom: 0 }}>
                    {m.citations.map((c) => (
                      <span key={c} className="topic-chip mono" style={{ fontSize: 11 }}>
                        {c}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}

          {sending && (
            <div className="chat-row chat-assistant">
              <div className="row-meta">Lectio is reviewing your course context…</div>
            </div>
          )}
        </div>

        <form className="chat-composer" onSubmit={(e) => void handleSubmit(e)}>
          <input
            className="input"
            placeholder={
              mode === "email_draft"
                ? "Describe the email to draft (e.g. ask advisor about COMP 233 prerequisite)…"
                : "Ask anything about your courses, deadlines, or analyzed lectures…"
            }
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={sending}
          />
          <button className="btn btn-primary" type="submit" disabled={sending || !input.trim()}>
            {sending ? "Thinking…" : mode === "email_draft" ? "Draft" : "Ask"}
          </button>
        </form>
      </section>
    </div>
  );
}
