import { Check, Copy } from "lucide-react";
import { useState } from "react";

export default function CopyButton({ value, label }: { value: string; label: string }) {
  const [done, setDone] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
    } catch {
      // clipboard refused (plain http, old browser): select-free fallback
      const area = document.createElement("textarea");
      area.value = value;
      document.body.appendChild(area);
      area.select();
      document.execCommand("copy");
      area.remove();
    }
    setDone(true);
    setTimeout(() => setDone(false), 1500);
  };
  return (
    <button onClick={copy} className="cursor-pointer rounded-md p-1.5 text-slate-400 hover:bg-white/10 hover:text-white" aria-label={`Copy ${label}`} title={`Copy ${label}`}>
      {done ? <Check className="size-4 text-emerald-400" /> : <Copy className="size-4" />}
    </button>
  );
}
