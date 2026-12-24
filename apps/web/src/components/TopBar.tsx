import type { SyncRun } from "../api";
import { formatRelativeTime } from "../utils/academic";
import { IconMenu, IconRefresh } from "./Icons";

interface TopBarProps {
  sectionTitle: string;
  breadcrumbTerm?: string | null;
  breadcrumbCourse?: string | null;
  latestSync: SyncRun | null;
  syncing: boolean;
  onOpenMobileMenu: () => void;
  onNavigateHome: () => void;
  onSync: () => void;
}

export function TopBar({
  sectionTitle,
  breadcrumbTerm,
  breadcrumbCourse,
  latestSync,
  syncing,
  onOpenMobileMenu,
  onNavigateHome,
  onSync,
}: TopBarProps) {
  const dotClass =
    latestSync?.status === "succeeded"
      ? "ok"
      : latestSync?.status === "failed"
        ? "err"
        : "";

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <div className="brand-group">
          <button
            className="btn btn-ghost mobile-menu-btn"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation"
          >
            <IconMenu size={17} />
          </button>

          {breadcrumbCourse ? (
            <>
              <button className="breadcrumb-link" onClick={onNavigateHome}>
                Overview
              </button>
              {breadcrumbTerm && (
                <>
                  <span className="breadcrumb-sep">/</span>
                  <span className="breadcrumb-item">{breadcrumbTerm}</span>
                </>
              )}
              <span className="breadcrumb-sep">/</span>
              <span className="breadcrumb-current mono">{breadcrumbCourse}</span>
            </>
          ) : (
            <span className="breadcrumb-current">{sectionTitle}</span>
          )}
        </div>

        <div className="topbar-controls">
          {latestSync && (
            <span className="sync-meta tabular" title={`Sync status: ${latestSync.status}`}>
              <span className={`status-dot ${dotClass}`} />
              <span>Synced {formatRelativeTime(latestSync.finished_at || latestSync.started_at)}</span>
            </span>
          )}
          <button className="btn btn-primary" onClick={onSync} disabled={syncing}>
            <IconRefresh size={14} className={syncing ? "spin" : undefined} />
            <span>{syncing ? "Syncing…" : "Sync Moodle"}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
