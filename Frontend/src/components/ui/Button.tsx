import { Loader2 } from "lucide-react";
import { useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { Link } from "react-router";
import { download } from "../../api/client";
import { useToast } from "./toast";

type Variant = "primary" | "secondary" | "danger";

const STYLES: Record<Variant, string> = {
  primary: "bg-primary text-on-primary border-primary hover:opacity-90",
  secondary: "bg-surface text-text border-control hover:bg-surface-2",
  danger: "bg-surface text-danger border-danger hover:bg-surface-2",
};

export const buttonClass = (variant: Variant = "secondary") =>
  `inline-flex min-h-11 items-center justify-center gap-2 rounded-lg border px-4 py-2 font-semibold disabled:cursor-not-allowed disabled:opacity-60 ${STYLES[variant]}`;

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  pending?: boolean;
}

export function Button({ variant, pending = false, children, className = "", ...props }: Props) {
  return (
    <button
      type="button"
      {...props}
      disabled={pending || props.disabled}
      aria-busy={pending || undefined}
      className={`${buttonClass(variant)} ${className}`}
    >
      {pending && <Loader2 aria-hidden className="size-4 animate-spin" />}
      {children}
    </button>
  );
}

export function ButtonLink({ to, variant, children }: { to: string; variant?: Variant; children: ReactNode }) {
  return (
    <Link to={to} className={buttonClass(variant)}>
      {children}
    </Link>
  );
}

/**
 * A file of the API (`href` starts with /api/). Fetched first, so that an ended session or a
 * damaged backup shows a message instead of being saved as the file.
 */
export function DownloadLink({ href, children }: { href: string; children: ReactNode }) {
  const toast = useToast();
  const [pending, setPending] = useState(false);
  const save = async () => {
    setPending(true);
    try {
      await download(href.replace(/^\/api\//, ""));
    } catch (error) {
      toast((error as Error).message, "error");
    } finally {
      setPending(false);
    }
  };
  return (
    <a
      href={href}
      aria-busy={pending || undefined}
      className={buttonClass()}
      onClick={(event) => {
        event.preventDefault();
        if (!pending) void save();
      }}
    >
      {pending && <Loader2 aria-hidden className="size-4 animate-spin" />}
      {children}
    </a>
  );
}
