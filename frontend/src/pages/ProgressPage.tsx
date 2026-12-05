import type { ScanStatus, ScanStep } from "../api/types";

const STEPS: { step: ScanStep; label: string }[] = [
  { step: "decompiling", label: "Decompiling the APK" },
  { step: "analyzing", label: "Checking for security issues" },
  { step: "scoring", label: "Scoring against OWASP MASVS" },
];
const ORDER: ScanStep[] = ["queued", "decompiling", "analyzing", "scoring", "ai_review", "done"];

export function ProgressPage({ scan, error }: { scan: ScanStatus | null; error: string | null }) {
  if (scan?.status === "failed") {
    return (
      <div className="mx-auto max-w-xl pt-24">
        <h1 className="text-large-title">This APK couldn't be scanned</h1>
        <p className="mt-3 text-body text-secondary">{scan.error ?? "The scan stopped unexpectedly."}</p>
        <a href="#/" className="mt-8 inline-block rounded-full bg-tint px-7 py-3 text-headline text-white">
          Scan another APK
        </a>
      </div>
    );
  }

  const current = ORDER.indexOf(scan?.step ?? "queued");
  return (
    <div className="mx-auto max-w-xl pt-24">
      <h1 className="text-large-title">Scanning</h1>
      <p className="mt-2 text-body text-secondary">This usually takes under a minute.</p>
      <ul className="mt-10 overflow-hidden rounded-group bg-group" aria-live="polite">
        {STEPS.map(({ step, label }) => {
          const idx = ORDER.indexOf(step);
          const state = current > idx ? "done" : current === idx ? "active" : "pending";
          return (
            <li key={step} className="flex items-center gap-4 border-b border-separator px-5 py-4 last:border-b-0">
              <StepIcon state={state} />
              <span className={state === "pending" ? "text-body text-tertiary" : "text-body text-label"}>{label}</span>
            </li>
          );
        })}
      </ul>
      {error && <p role="alert" className="mt-4 text-callout text-sev-high">{error}</p>}
    </div>
  );
}

function StepIcon({ state }: { state: "done" | "active" | "pending" }) {
  if (state === "done")
    return (
      <svg width="24" height="24" viewBox="0 0 24 24" aria-label="Done">
        <circle cx="12" cy="12" r="11" fill="#30D158" />
        <path d="M7 12.5l3.2 3.2L17 9" fill="none" stroke="#000" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    );
  if (state === "active")
    return (
      <svg width="24" height="24" viewBox="0 0 24 24" className="spinner" aria-label="In progress">
        <circle cx="12" cy="12" r="9.5" fill="none" stroke="rgba(235,235,245,0.18)" strokeWidth="3" />
        <path d="M12 2.5a9.5 9.5 0 019.5 9.5" fill="none" stroke="#0A84FF" strokeWidth="3" strokeLinecap="round" />
      </svg>
    );
  return (
    <svg width="24" height="24" viewBox="0 0 24 24" aria-label="Waiting">
      <circle cx="12" cy="12" r="10" fill="none" stroke="rgba(235,235,245,0.3)" strokeWidth="2" />
    </svg>
  );
}
