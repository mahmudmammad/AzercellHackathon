import { useState } from "react";

export function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard blocked: leave label unchanged */
    }
  };
  return (
    <button type="button" onClick={copy} className="text-subhead font-medium text-tint hover:opacity-80">
      {copied ? "Copied" : "Copy"}
    </button>
  );
}
