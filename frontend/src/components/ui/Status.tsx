import type { ReactNode } from "react";

type Tone = "success" | "warning" | "error" | "info" | "neutral";
export function Status({ tone, children }: { tone: Tone; children: ReactNode }) {
  return <span className={`ui-status status--${tone}`}><span aria-hidden="true">●</span>{children}</span>;
}
