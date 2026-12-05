import { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import type { ScanResult, ScanSummary } from "./api/types";
import { CloseIcon, LogoMark, MenuIcon } from "./components/Icons";
import { Sidebar } from "./components/Sidebar";
import { ExportPage } from "./pages/ExportPage";
import { HistoryPage } from "./pages/HistoryPage";
import { ScanPage } from "./pages/ScanPage";
import { UploadPage } from "./pages/UploadPage";

/** Tiny hash router: "#/" home, "#/history", "#/export[/<id>]", "#/scan/<id>". */
function useHashRoute(): string {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const onChange = () => {
      setHash(window.location.hash);
      window.scrollTo({ top: 0 });
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return hash;
}

export default function App() {
  const hash = useHashRoute();
  const scanId = hash.match(/^#\/scan\/([\w-]+)$/)?.[1] ?? null;
  const exportMatch = hash.match(/^#\/export(?:\/([\w-]+))?$/);
  const route = scanId ? "scan" : exportMatch ? "export" : hash === "#/history" ? "history" : "home";
  // The Export tab opens on the report you looked at last
  const [lastScanId, setLastScanId] = useState<string | null>(null);
  useEffect(() => {
    if (scanId) setLastScanId(scanId);
  }, [scanId]);

  const [recent, setRecent] = useState<ScanSummary[]>([]);
  const [report, setReport] = useState<ScanResult | null>(null);
  const [online, setOnline] = useState<boolean | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  const refreshRecent = useCallback(() => {
    api.listScans(30).then(setRecent).catch(() => undefined);
  }, []);

  useEffect(refreshRecent, [hash, refreshRecent]);
  useEffect(() => {
    if (!scanId) setReport(null);
  }, [scanId]);

  useEffect(() => {
    const check = () => api.health().then(() => setOnline(true)).catch(() => setOnline(false));
    check();
    const id = window.setInterval(check, 10_000);
    return () => window.clearInterval(id);
  }, []);

  const onReport = useCallback((r: ScanResult | null) => {
    setReport(r);
    if (r) refreshRecent();
  }, [refreshRecent]);

  const sidebar = (
    <Sidebar route={route} activeScanId={scanId} exportScanId={exportMatch?.[1] ?? lastScanId} report={report} recent={recent} online={online}
      onNavigate={() => setMenuOpen(false)} />
  );

  return (
    <div className="min-h-screen lg:pl-[272px]">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 hidden w-[272px] border-r border-separator bg-[#161618]/90 backdrop-blur-xl lg:block">
        {sidebar}
      </aside>

      {/* Compact top bar + slide-over sidebar below lg */}
      <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-separator bg-bg/75 px-4 backdrop-blur-xl backdrop-saturate-150 lg:hidden">
        <a href="#/" className="flex items-center gap-2.5">
          <LogoMark size={26} />
          <span className="text-headline">Panopticon</span>
        </a>
        <button type="button" onClick={() => setMenuOpen(true)} aria-label="Open menu" aria-expanded={menuOpen}
          className="rounded-lg p-2 text-tint hover:bg-white/[0.07]">
          <MenuIcon size={24} />
        </button>
      </header>
      {menuOpen && (
        <div className="fixed inset-0 z-30 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div className="absolute inset-0 bg-black/60" onClick={() => setMenuOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-[290px] max-w-[85vw] border-r border-separator bg-[#161618]">
            <button type="button" onClick={() => setMenuOpen(false)} aria-label="Close menu"
              className="absolute right-3 top-4 rounded-lg p-1.5 text-secondary hover:bg-white/[0.07]">
              <CloseIcon />
            </button>
            {sidebar}
          </aside>
        </div>
      )}

      <main className="mx-auto max-w-[1040px] px-4 pb-24 sm:px-8">
        {route === "scan" && scanId ? (
          <ScanPage key={scanId} scanId={scanId} onReport={onReport} />
        ) : route === "export" ? (
          <ExportPage scanId={exportMatch?.[1] ?? lastScanId} scans={recent} />
        ) : route === "history" ? (
          <HistoryPage scans={recent} />
        ) : (
          <UploadPage recent={recent} />
        )}
      </main>
    </div>
  );
}
