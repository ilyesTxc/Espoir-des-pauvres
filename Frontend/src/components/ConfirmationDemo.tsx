import { CircleCheck, CircleX, Heart, RotateCcw } from "lucide-react";
import { useState } from "react";
import type { Actor } from "../data";

/** A working copy of the page a secondary actor opens from their personal link (nothing is sent). */
export default function ConfirmationDemo({ actor }: { actor: Actor }) {
  const spec = actor.confirmation!;
  const [step, setStep] = useState(0);
  const [outcome, setOutcome] = useState<"pending" | "confirmed" | "refused">("pending");
  const [reason, setReason] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const current = spec.steps[step];
  const finished = outcome === "refused" || (outcome === "confirmed" && step === spec.steps.length - 1);

  const reset = () => {
    setStep(0);
    setOutcome("pending");
    setReason("");
    setValues({});
    setError("");
  };
  const confirm = () => {
    const missing = current.inputs?.filter((i) => !values[i.name]?.trim());
    if (missing?.length) {
      setError(`${missing.map((m) => m.label).join(" and ")} required.`);
      return;
    }
    setError("");
    setOutcome("confirmed");
  };
  const refuse = () => {
    if (!reason.trim()) {
      setError("Please give the reason for the refusal.");
      return;
    }
    setError("");
    setOutcome("refused");
  };

  return (
    <div className="overflow-hidden rounded-2xl border border-white/10 bg-white text-slate-800 shadow-2xl shadow-violet-950/50">
      <div className="flex items-center justify-between bg-gradient-to-r from-indigo-900 to-violet-900 px-5 py-3 text-white">
        <span className="flex items-center gap-2 text-sm font-semibold"><Heart className="size-4" /> L'espoir des Pauvres</span>
        <span className="rounded-full bg-white/15 px-2.5 py-0.5 text-xs">Preview · nothing is sent</span>
      </div>
      <div className="space-y-5 p-6">
        <div>
          <h3 className="text-2xl font-bold text-slate-900">Order {spec.order}</h3>
          <p className="mt-1 text-slate-600">Hello. {current.prompt}</p>
        </div>
        <dl className="grid grid-cols-[max-content_1fr] gap-x-6 gap-y-1.5 text-sm">
          {spec.rows.map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="font-semibold text-slate-500">{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>

        {outcome === "pending" && (
          <div className={`grid gap-4 ${step === 0 ? "sm:grid-cols-2" : ""}`}>
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
              {current.inputs?.map((input) => (
                <label key={input.name} className="mb-3 block text-sm font-semibold">
                  {input.label}
                  <input
                    type={input.type}
                    value={values[input.name] ?? ""}
                    onChange={(e) => setValues({ ...values, [input.name]: e.target.value })}
                    className="mt-1 block w-full rounded-lg border border-slate-400 bg-white px-3 py-2 font-normal"
                  />
                </label>
              ))}
              <button onClick={confirm} className="btn w-full bg-green-700 py-3 text-base text-white hover:bg-green-800">
                <CircleCheck className="size-5" /> {current.confirmLabel}
              </button>
            </div>
            {step === 0 && (
              <div className="rounded-xl border border-red-200 bg-red-50 p-4">
                <label className="block text-sm font-semibold">
                  Reason for refusal
                  <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2} className="mt-1 block w-full rounded-lg border border-slate-400 bg-white px-3 py-2 font-normal" />
                </label>
                <button onClick={refuse} className="btn mt-3 w-full bg-red-700 py-3 text-base text-white hover:bg-red-800">
                  <CircleX className="size-5" /> I refuse
                </button>
              </div>
            )}
          </div>
        )}
        {error && <p role="alert" className="rounded-lg bg-red-50 px-4 py-2 text-sm font-semibold text-red-800">⚠ {error}</p>}

        {outcome !== "pending" && (
          <div className={`rounded-xl p-5 ${outcome === "refused" ? "bg-red-50 text-red-900" : "bg-emerald-50 text-emerald-900"}`}>
            <p className="font-bold">{outcome === "refused" ? "Refusal recorded" : "Thank you"}</p>
            <p className="mt-1 text-sm">
              {outcome === "refused" ? `Your refusal of order ${spec.order} has been recorded. The association has been informed.` : current.result}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {!finished && (
                <button onClick={() => { setStep(step + 1); setOutcome("pending"); }} className="btn bg-indigo-700 text-white hover:bg-indigo-800">
                  Open the link again (next step)
                </button>
              )}
              <button onClick={reset} className="btn border border-slate-300 text-slate-700 hover:bg-slate-100">
                <RotateCcw className="size-4" /> Try again
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
