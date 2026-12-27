import { ArrowRight, RotateCcw } from "lucide-react";
import { useState } from "react";
import { stages } from "../data";

const ORDER = ["in-progress", "awaiting", "confirmed", "received"];

export default function Lifecycle() {
  const [id, setId] = useState("in-progress");
  const stage = stages.find((s) => s.id === id)!;
  const terminal = stage.next.length === 0;

  return (
    <div className="card p-6 md:p-8">
      <ol className="flex flex-wrap gap-2" aria-label="States of an offer">
        {stages.map((s) => {
          const active = s.id === id;
          const done = ORDER.indexOf(s.id) >= 0 && ORDER.indexOf(s.id) < ORDER.indexOf(id);
          return (
            <li key={s.id}>
              <button
                onClick={() => setId(s.id)}
                aria-current={active ? "step" : undefined}
                className={`cursor-pointer rounded-full border px-3.5 py-1.5 text-sm font-medium transition ${
                  active
                    ? "border-transparent bg-gradient-to-r from-violet-600 to-blue-600 text-white shadow-lg shadow-violet-900/40"
                    : done
                      ? "border-violet-400/40 bg-violet-500/10 text-violet-200"
                      : "border-white/10 text-slate-400 hover:border-violet-400/50 hover:text-white"
                }`}
              >
                {s.label}
              </button>
            </li>
          );
        })}
      </ol>
      <div className="mt-6 grid gap-6 md:grid-cols-[1fr_auto] md:items-end">
        <div>
          <p className="eyebrow">Done by: {stage.actor}</p>
          <h3 className="mt-2 text-2xl font-bold text-white">{stage.label}</h3>
          <p className="mt-2 max-w-2xl text-slate-300">{stage.text}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {stage.next.map((n) => (
            <button key={n} onClick={() => setId(n)} className="btn-primary">
              {stages.find((s) => s.id === n)!.label} <ArrowRight className="size-4" />
            </button>
          ))}
          {(terminal || id !== "in-progress") && (
            <button onClick={() => setId("in-progress")} className="btn-ghost">
              <RotateCcw className="size-4" /> Start again
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
