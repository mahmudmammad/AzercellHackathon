import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import type { CheckCategory, ScanSummary } from "../api/types";
import { GradeBadge } from "../components/GradeBadge";
import { CategoryIcon, ChevronRight } from "../components/Icons";
import { CATEGORY_NAME } from "../components/labels";
import { timeAgo } from "../components/time";
import { goTo } from "../router";

const MAX_BYTES = 150 * 1024 * 1024;

const CATEGORY_BLURB: Record<string, string> = {
  "MASVS-STORAGE": "Hardcoded keys and passwords, plain SharedPreferences, external storage, logs.",
  "MASVS-CRYPTO": "ECB mode, DES and RC4, MD5 and SHA-1, hardcoded keys and IVs, weak random.",
  "MASVS-NETWORK": "Cleartext HTTP, trust-all certificates, disabled hostname checks, pinning.",
  "MASVS-PLATFORM": "Exported components, dangerous permissions, risky WebView settings.",
  "MASVS-CODE": "Outdated minimum Android version and other code-quality risks.",
  "MASVS-RESILIENCE": "Debuggable builds and missing root or tamper detection.",
};

const SAMPLE_INFO: Record<string, { title: string; blurb: string; tint: string }> = {
  "InsecureBankv2.apk": {
    title: "InsecureBankv2",
    blurb: "A banking app with hardcoded credentials, weak crypto and exported screens.",
    tint: "#30D158",
  },
  "DIVA.apk": {
    title: "DIVA",
    blurb: "Damn Insecure and Vulnerable App: insecure storage, logging and access control.",
    tint: "#BF5AF2",
  },
};

export function UploadPage({ recent }: { recent: ScanSummary[] }) {
  const [samples, setSamples] = useState<string[]>([]);
  const [checks, setChecks] = useState<CheckCategory[]>([]);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.listSamples().then(setSamples).catch(() => setSamples([]));
    api.listChecks().then(setChecks).catch(() => setChecks([]));
  }, []);

  const start = async (run: () => Promise<{ id: string }>) => {
    setBusy(true);
    setError(null);
    try {
      const scan = await run();
      goTo(`/scan/${scan.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed.");
      setBusy(false);
    }
  };

  const handleFile = (file: File | undefined) => {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".apk")) {
      setError("Choose an .apk file.");
      return;
    }
    if (file.size > MAX_BYTES) {
      setError("This APK is larger than 150 MB. Upload a smaller build.");
      return;
    }
    start(() => api.uploadApk(file));
  };

  const totalChecks = checks.reduce((n, c) => n + c.checks, 0);

  return (
    <div className="pt-10 lg:pt-16">
      {/* Hero + drop zone */}
      <section className="grid items-center gap-10 xl:grid-cols-[1fr_440px]">
        <div>
          <h1 className="text-[40px] font-bold leading-[48px] tracking-tight sm:text-[52px] sm:leading-[60px]">
            Find security issues in your Android app.
          </h1>
          <p className="mt-4 max-w-[46ch] text-title-2 font-normal text-secondary">
            Upload an APK. You'll get a graded report mapped to OWASP MASVS, with a Kotlin fix for every finding.
          </p>
        </div>

        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); handleFile(e.dataTransfer.files[0]); }}
          className={`flex flex-col items-center rounded-sheet border-2 border-dashed px-6 py-12 text-center transition-colors ${
            dragging ? "border-tint bg-tint/10" : "border-separator bg-group"
          }`}
        >
          <svg width="44" height="44" viewBox="0 0 24 24" aria-hidden className="text-tint">
            <path d="M12 16V4m0 0l-4.5 4.5M12 4l4.5 4.5M5 15v3a2 2 0 002 2h10a2 2 0 002-2v-3" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <p className="mt-4 text-title-2">Drop an APK here</p>
          <p className="mt-1 text-callout text-secondary">Up to 150 MB. Results usually take under a minute.</p>
          <button
            type="button"
            disabled={busy}
            onClick={() => input.current?.click()}
            className="mt-6 rounded-full bg-tint px-7 py-3 text-headline text-white hover:bg-[#409CFF] disabled:opacity-50"
          >
            {busy ? "Uploading…" : "Choose APK"}
          </button>
          <input ref={input} type="file" accept=".apk,application/vnd.android.package-archive" className="hidden"
            onChange={(e) => handleFile(e.target.files?.[0])} />
          {error && <p role="alert" className="mt-4 text-callout text-sev-critical">{error}</p>}
        </div>
      </section>

      {/* Sample apps */}
      {samples.length > 0 && (
        <section className="mt-16">
          <h2 className="text-title-2">Try a sample app</h2>
          <p className="mt-1 text-callout text-secondary">Deliberately vulnerable apps used for security training.</p>
          <div className="mt-5 grid gap-4 md:grid-cols-2">
            {samples.map((name) => {
              const info = SAMPLE_INFO[name] ?? { title: name.replace(/\.apk$/, ""), blurb: "Bundled sample APK.", tint: "#8E8E93" };
              return (
                <button key={name} type="button" disabled={busy} onClick={() => start(() => api.scanSample(name))}
                  className="group flex items-center gap-4 rounded-sheet bg-group p-5 text-left hover:bg-elevated disabled:opacity-50">
                  <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-[14px] text-title-2 text-white"
                    style={{ backgroundColor: info.tint }} aria-hidden>
                    {info.title.charAt(0)}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-headline">{info.title}</span>
                    <span className="mt-0.5 block text-subhead text-secondary">{info.blurb}</span>
                  </span>
                  <span className="shrink-0 rounded-full bg-fill px-4 py-1.5 text-subhead font-semibold text-tint group-hover:bg-tint group-hover:text-white">
                    Scan
                  </span>
                </button>
              );
            })}
          </div>
        </section>
      )}

      {/* What gets checked */}
      {checks.length > 0 && (
        <section className="mt-16">
          <h2 className="text-title-2">What gets checked</h2>
          <p className="mt-1 text-callout text-secondary">
            {totalChecks} checks across six OWASP MASVS categories, run on the decompiled code, manifest and resources.
          </p>
          <ul className="mt-5 grid gap-px overflow-hidden rounded-sheet bg-separator sm:grid-cols-2 lg:grid-cols-3">
            {checks.map((c) => (
              <li key={c.category} className="bg-group p-5">
                <div className="flex items-center gap-3">
                  <CategoryIcon category={c.category} size={32} />
                  <span className="text-headline">{CATEGORY_NAME[c.category] ?? c.category}</span>
                  <span className="ml-auto text-footnote text-secondary">{c.checks} {c.checks === 1 ? "check" : "checks"}</span>
                </div>
                <p className="mt-3 text-subhead text-secondary">{CATEGORY_BLURB[c.category]}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Recent scans */}
      {recent.length > 0 && (
        <section className="mt-16">
          <div className="flex items-baseline justify-between">
            <h2 className="text-title-2">Recent scans</h2>
            <a href="#/history" className="text-body text-tint hover:opacity-80">See all</a>
          </div>
          <ul className="mt-5 overflow-hidden rounded-group bg-group">
            {recent.slice(0, 4).map((s) => (
              <li key={s.id} className="border-b border-separator last:border-b-0">
                <a href={`#/scan/${s.id}`} className="flex items-center gap-4 px-5 py-3.5 hover:bg-elevated/50">
                  <GradeBadge grade={s.grade} size={36} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-headline">{s.app_name ?? s.file_name ?? "Scanning…"}</span>
                    <span className="block truncate text-subhead text-secondary">
                      {s.findings} findings, {timeAgo(s.created_at).toLowerCase()}
                    </span>
                  </span>
                  <ChevronRight size={18} className="shrink-0 text-tertiary" />
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
