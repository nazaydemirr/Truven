import type { ButtonHTMLAttributes, ReactNode } from "react";

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { loading?: boolean; children: ReactNode };

export function Button({ children, loading = false, className = "", disabled, ...props }: ButtonProps) {
  return <button {...props} disabled={disabled || loading} aria-busy={loading || undefined} className={`ui-button ${className}`.trim()}>
    {loading && <span className="ui-spinner" aria-hidden="true" />} {children}
  </button>;
}
