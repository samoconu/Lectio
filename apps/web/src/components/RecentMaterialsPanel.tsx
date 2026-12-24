import { api, Material } from "../api";
import {
  formatBytes,
  formatRelativeTime,
  formatShortCode,
  getCourseColor,
  getFileBadge,
} from "../utils/academic";
import { IconDownload } from "./Icons";

interface RecentMaterialsPanelProps {
  materials: Material[];
  limit?: number;
}

export function RecentMaterialsPanel({ materials, limit = 8 }: RecentMaterialsPanelProps) {
  const shown = materials.slice(0, limit);

  return (
    <section className="panel">
      <div className="panel-header">
        <h3 className="panel-title">
          <span>Recent Course Materials</span>
          <span className="panel-count tabular">{materials.length}</span>
        </h3>
      </div>

      {shown.length === 0 ? (
        <div className="empty-state">No course materials indexed yet.</div>
      ) : (
        <div className="row-list">
          {shown.map((m) => {
            const code = formatShortCode(m.course_shortname);
            const color = getCourseColor(m.course_shortname);
            const badge = getFileBadge(m.filename, m.mime_type);
            const size = formatBytes(m.file_size);
            const stamp = formatRelativeTime(m.remote_modified_at || m.updated_at);
            return (
              <div key={m.id} className="row-item">
                <div className="file-row-left">
                  <span className={`file-badge tone-${badge.tone}`}>{badge.label}</span>
                  <div className="row-main">
                    <div className="row-heading">
                      {code && (
                        <span className="code-label" style={{ backgroundColor: color.soft, color: color.hex }}>
                          <span className="code-dot" style={{ backgroundColor: color.hex }} />
                          {code}
                        </span>
                      )}
                      <span className="row-title">{m.filename}</span>
                    </div>
                    <div className="row-meta tabular">
                      {m.section_name || "General"}
                      {size ? ` · ${size}` : ""}
                      {` · ${stamp}`}
                    </div>
                  </div>
                </div>
                <div className="row-right">
                  {m.doc_type !== "unclassified" && <span className="doc-tag">{m.doc_type}</span>}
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
  );
}
