import type { ReactNode } from "react";
import type { ScanResult, ScanSummary } from "../api/types";
import { GradeBadge } from "./GradeBadge";
import { CategoryIcon, ClockIcon, ExportIcon, GaugeIcon, InfoIcon, LogoMark, PlusIcon } from "./Icons";
import { CATEGORY_NAME, categoryOf } from "./labels";
import { timeAgo } from "./time";

export interface SidebarProps {
  route: string;
  activeScanId: string | null;
  exportScanId: string | null;
  report: ScanResult | null;
  recent: ScanSummary[];
  online: boolean | null;
  onNavigate?: () => void;
}

export const scrollToSection = (id: string) =>
  document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

function Item({ href, onClick, active, icon, children, trailing }: {
  href?: string; onClick?: () => void; active?: boolean; icon: ReactNode; children: ReactNode; trailing?: ReactNode;
}) {
  const cls = `flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-callout transition-colors ${
    active ? "bg-tint text-white" : "text-label hover:bg-white/[0.07]"
  }`;
  const inner = (
    <>
      <span className={active ? "text-white" : "text-tint"}>{icon}</span>
      <span className="min-w-0 flex-1 truncate">{children}</span>
      {trailing && <span className={`text-footnote ${active ? "text-white/80" : "text-secondary"}`}>{trailing}</span>}
    </>
  );
  return href ? (
    <a href={href} className={cls} aria-current={active ? "page" : undefined}>{inner}</a>
  ) : (
    <button type="button" onClick={onClick} className={cls}>{inner}</button>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mt-6">
      <h2 className="px-3 pb-1.5 text-footnote font-semibold text-secondary">{title}</h2>
      <div className="space-y-0.5">{children}</div>
    </div>
  );
}

export function Sidebar({ route, activeScanId, exportScanId, report, recent, online, onNavigate }: SidebarProps) {
  const categories = report
    ? report.scores.filter((s) => report.findings.some((f) => categoryOf(f.masvs) === s.category))
    : [];
  const jump = (id: string) => () => {
    scrollToSection(id);
    onNavigate?.();
  };

  return (
    <nav aria-label="Main" className="flex h-full flex-col px-3 pb-4 pt-5" onClick={(e) => {
      if ((e.target as HTMLElement).closest("a")) onNavigate?.();
    }}>
      <a href="#/" className="flex items-center gap-2.5 px-3">
        <LogoMark />
        <span className="text-headline">Panopticon</span>
      </a>

      <div className="mt-6 space-y-0.5">
        <Item href="#/" active={route === "home"} icon={<PlusIcon />}>New scan</Item>
        <Item href="#/history" active={route === "history"} icon={<ClockIcon />}>History</Item>
        <Item href={exportScanId ? `#/export/${exportScanId}` : "#/export"} active={route === "export"} icon={<ExportIcon />}>Export</Item>
      </div>

      <div className="-mx-3 min-h-0 flex-1 overflow-y-auto px-3">
        {report && (
          <Group title="This report">
            <Item onClick={jump("overview")} icon={<GaugeIcon />} trailing={report.grade}>Overview</Item>
            {categories.map((s) => (
              <Item key={s.category} onClick={jump(s.category)} icon={<CategoryIcon category={s.category} size={20} />}
                trailing={report.findings.filter((f) => categoryOf(f.masvs) === s.category).length}>
                {CATEGORY_NAME[s.category] ?? s.category}
              </Item>
            ))}
            <Item onClick={jump("about")} icon={<InfoIcon />}>About this build</Item>
          </Group>
        )}

        {recent.length > 0 && (
          <Group title="Recent scans">
            {recent.slice(0, 6).map((s) => (
              <a key={s.id} href={`#/scan/${s.id}`} aria-current={s.id === activeScanId ? "page" : undefined}
                className={`flex items-center gap-3 rounded-lg px-3 py-2 transition-colors ${
                  s.id === activeScanId ? "bg-white/[0.12]" : "hover:bg-white/[0.07]"
                }`}>
                <GradeBadge grade={s.grade} size={26} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-callout">{s.app_name ?? s.file_name ?? "Scanning…"}</span>
                  <span className="block text-footnote text-secondary">{timeAgo(s.created_at)}</span>
                </span>
              </a>
            ))}
          </Group>
        )}
      </div>

      <div className="mt-4 flex items-center gap-2 border-t border-separator px-3 pt-4 text-footnote text-secondary">
        <span className={`h-2 w-2 rounded-full ${online === null ? "bg-sev-info" : online ? "bg-good" : "bg-sev-critical"}`} aria-hidden />
        {online === null ? "Connecting to scanner" : online ? "Scanner online" : "Scanner offline"}
      </div>
    </nav>
  );
}
