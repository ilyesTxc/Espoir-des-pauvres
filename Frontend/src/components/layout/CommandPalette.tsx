/**
 * Ctrl+K (Cmd+K): a box to go to a page, or to open an item or an offer by its reference.
 * "?": the list of the keyboard shortcuts.
 */
import { Command } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useNavigate } from "react-router";
import { Button } from "../ui/Button";
import { MODULES } from "./modules";

const SHORTCUTS = [
  ["Ctrl+K or Cmd+K", "Go to a page, or open an item or an offer by its reference"],
  ["?", "Show this list"],
  ["↑ ↓ then Enter", "Choose in the box"],
  ["Esc", "Close a box"],
];

interface Choice {
  label: string;
  to: string;
}

/** "o-2026-001" is an offer, "ref-0012" or "12" an item: the page says if it does not exist. */
function byReference(text: string): Choice[] {
  const typed = text.trim().toUpperCase();
  if (/^O-\d{4}-\d+$/.test(typed)) return [{ label: `Open offer ${typed}`, to: `/app/offers/${typed}` }];
  const number = /^(?:REF-?)?(\d+)$/.exec(typed)?.[1];
  if (!number) return [];
  const reference = `REF-${number.padStart(4, "0")}`;
  return [{ label: `Open item ${reference}`, to: `/app/stock/items/${reference}` }];
}

function pages(admin: boolean): Choice[] {
  return [
    ...MODULES.filter((module) => !module.admin || admin).map(({ label, to }) => ({ label, to })),
    { label: "New offer", to: "/app/offers/new" },
    { label: "Help", to: "/app/help" },
  ];
}

function useDialog(open: boolean) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (open && !ref.current?.open) ref.current?.showModal();
    if (!open && ref.current?.open) ref.current.close();
  }, [open]);
  return ref;
}

const DIALOG = "m-auto mt-20 w-[min(36rem,calc(100vw-2rem))] rounded-xl border border-line bg-surface p-0 text-text backdrop:bg-black/60";

function Box({ admin, onClose }: { admin: boolean; onClose: () => void }) {
  const navigate = useNavigate();
  const [text, setText] = useState("");
  const [active, setActive] = useState(0);
  const words = text.trim().toLowerCase();
  // The pages whose name starts with what is typed come first.
  const rank = (page: Choice) => (page.label.toLowerCase().startsWith(words) ? 0 : 1);
  const matching = pages(admin)
    .filter((page) => page.label.toLowerCase().includes(words))
    .sort((a, b) => rank(a) - rank(b));
  const choices = [...byReference(text), ...matching];

  const go = (choice: Choice | undefined) => {
    if (!choice) return;
    onClose();
    navigate(choice.to);
  };
  const key = (event: KeyboardEvent) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) {
      event.preventDefault();
      if (choices.length) setActive((active + step + choices.length) % choices.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      go(choices[active]);
    }
  };

  return (
    <div className="flex flex-col gap-2 p-3">
      <input
        autoFocus
        role="combobox"
        aria-label="Page or reference"
        aria-expanded
        aria-controls="palette-choices"
        aria-activedescendant={choices[active] ? `palette-${active}` : undefined}
        placeholder="Page, REF-0012 or O-2026-001"
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          setActive(0);
        }}
        onKeyDown={key}
        className="min-h-11 w-full rounded-lg border border-control bg-surface px-3"
      />
      <ul id="palette-choices" role="listbox" aria-label="Choices" className="max-h-[50vh] overflow-auto">
        {choices.map((choice, index) => (
          <li
            key={choice.to}
            id={`palette-${index}`}
            role="option"
            aria-selected={index === active}
            onClick={() => go(choice)}
            onMouseMove={() => setActive(index)}
            className={`flex min-h-11 cursor-pointer items-center rounded-lg px-3 ${index === active ? "bg-primary font-semibold text-on-primary" : ""}`}
          >
            {choice.label}
          </li>
        ))}
      </ul>
      {choices.length === 0 && <p className="px-3 text-muted">Nothing matches.</p>}
    </div>
  );
}

export function CommandPalette({ admin }: { admin: boolean }) {
  const [open, setOpen] = useState<"palette" | "shortcuts" | null>(null);
  const palette = useDialog(open === "palette");
  const shortcuts = useDialog(open === "shortcuts");

  useEffect(() => {
    const listen = (event: globalThis.KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen("palette");
      } else if (event.key === "?" && !(event.target as HTMLElement).closest("input, textarea, select, dialog")) {
        event.preventDefault();
        setOpen("shortcuts");
      }
    };
    window.addEventListener("keydown", listen);
    return () => window.removeEventListener("keydown", listen);
  }, []);

  const close = () => setOpen(null);
  return (
    <>
      <Button onClick={() => setOpen("palette")} aria-label="Go to a page or a reference (Ctrl+K)" aria-keyshortcuts="Control+K Meta+K">
        <Command aria-hidden className="size-4" />
      </Button>
      <dialog ref={palette} onClose={close} aria-label="Go to" className={DIALOG}>
        {open === "palette" && <Box admin={admin} onClose={close} />}
      </dialog>
      <dialog ref={shortcuts} onClose={close} aria-label="Keyboard shortcuts" className={DIALOG}>
        {open === "shortcuts" && (
          <div className="flex flex-col gap-3 p-5">
            <h2>Keyboard shortcuts</h2>
            <dl className="grid gap-2 sm:grid-cols-[max-content_1fr] sm:gap-x-5">
              {SHORTCUTS.map(([keys, what]) => (
                <div key={keys} className="contents">
                  <dt>
                    <kbd className="rounded border border-control px-2 py-0.5 font-semibold">{keys}</kbd>
                  </dt>
                  <dd>{what}</dd>
                </div>
              ))}
            </dl>
            <Button className="self-end" onClick={close}>
              Close
            </Button>
          </div>
        )}
      </dialog>
    </>
  );
}
