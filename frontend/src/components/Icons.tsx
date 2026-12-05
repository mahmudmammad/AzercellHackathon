/** Small SF Symbols-style line icons (24px grid, currentColor). */
import type { ReactNode } from "react";

function Icon({ children, size = 20, className = "" }: { children: ReactNode; size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9"
      strokeLinecap="round" strokeLinejoin="round" aria-hidden className={className}>
      {children}
    </svg>
  );
}

type P = { size?: number; className?: string };

export const PlusIcon = (p: P) => <Icon {...p}><circle cx="12" cy="12" r="9" /><path d="M12 8v8M8 12h8" /></Icon>;
export const ClockIcon = (p: P) => <Icon {...p}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></Icon>;
export const MenuIcon = (p: P) => <Icon {...p}><path d="M4 7h16M4 12h16M4 17h16" /></Icon>;
export const CloseIcon = (p: P) => <Icon {...p}><path d="M6 6l12 12M18 6L6 18" /></Icon>;
export const GaugeIcon = (p: P) => <Icon {...p}><path d="M4 16a8 8 0 1116 0" /><path d="M12 16l4-5" /></Icon>;
export const InfoIcon = (p: P) => <Icon {...p}><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></Icon>;
export const SparkleIcon = (p: P) => <Icon {...p}><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z" /></Icon>;
export const ExportIcon = (p: P) => <Icon {...p}><path d="M12 4v11M7.5 10.5L12 15l4.5-4.5" /><path d="M5 15v3a2 2 0 002 2h10a2 2 0 002-2v-3" /></Icon>;
export const ChevronRight = (p: P) => <Icon {...p}><path d="M9 6l6 6-6 6" /></Icon>;

/** Panopticon mark: a watchtower's eye, concentric rings. */
export const LogoMark = ({ size = 28 }: { size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden>
    <rect width="32" height="32" rx="8" fill="#0A84FF" />
    <circle cx="16" cy="16" r="9" fill="none" stroke="#fff" strokeWidth="2.2" />
    <circle cx="16" cy="16" r="4" fill="#fff" />
  </svg>
);

const CATEGORY_PATHS: Record<string, ReactNode> = {
  "MASVS-STORAGE": (<><ellipse cx="12" cy="6" rx="7" ry="2.8" /><path d="M5 6v12c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8V6M5 12c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8" /></>),
  "MASVS-CRYPTO": (<><circle cx="8" cy="15" r="4" /><path d="M11 12l8-8M16 7l2.5 2.5M14 9l2 2" /></>),
  "MASVS-NETWORK": (<><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z" /></>),
  "MASVS-PLATFORM": (<><rect x="6.5" y="2.5" width="11" height="19" rx="2.5" /><path d="M10.5 18.5h3" /></>),
  "MASVS-CODE": (<><path d="M8.5 7L4 12l4.5 5M15.5 7L20 12l-4.5 5M13.5 5l-3 14" /></>),
  "MASVS-RESILIENCE": (<><path d="M12 3l7.5 3v5.5c0 4.6-3.2 8.3-7.5 9.5-4.3-1.2-7.5-4.9-7.5-9.5V6z" /><path d="M9 12l2.2 2.2L15.5 10" /></>),
};

export const CATEGORY_TINT: Record<string, string> = {
  "MASVS-STORAGE": "#FF9F0A",
  "MASVS-CRYPTO": "#BF5AF2",
  "MASVS-NETWORK": "#0A84FF",
  "MASVS-PLATFORM": "#30D158",
  "MASVS-CODE": "#64D2FF",
  "MASVS-RESILIENCE": "#FF375F",
};

/** iOS Settings-style icon: white glyph on a colored rounded square. */
export function CategoryIcon({ category, size = 30 }: { category: string; size?: number }) {
  return (
    <span
      className="inline-flex shrink-0 items-center justify-center text-white"
      style={{ width: size, height: size, borderRadius: size * 0.24, backgroundColor: CATEGORY_TINT[category] ?? "#8E8E93" }}
    >
      <Icon size={size * 0.62}>{CATEGORY_PATHS[category]}</Icon>
    </span>
  );
}
