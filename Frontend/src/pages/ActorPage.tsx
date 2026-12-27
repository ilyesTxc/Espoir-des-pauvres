import { ArrowLeft, ChevronDown, ExternalLink, LogIn, Mail } from "lucide-react";
import { useState } from "react";
import ConfirmationDemo from "../components/ConfirmationDemo";
import { actorById, actors, appLink, LOGIN_URL } from "../data";
import { actorHref } from "../router";

export default function ActorPage({ id }: { id: string }) {
  const actor = actorById(id);
  const [open, setOpen] = useState<number | null>(0);

  if (!actor) {
    return (
      <main className="mx-auto max-w-3xl px-5 py-24 text-center">
        <h1 className="text-3xl font-bold text-white">Unknown actor</h1>
        <a href="#/" className="btn-primary mt-6"><ArrowLeft className="size-4" /> Back to the home page</a>
      </main>
    );
  }

  const index = actors.indexOf(actor);
  const next = actors[(index + 1) % actors.length];
  const allOpen = open === -1;

  return (
    <main className="mx-auto max-w-7xl px-5 pt-12">
      <a href="#/" className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-white"><ArrowLeft className="size-4" /> Home</a>

      <header className="mt-6 grid gap-8 lg:grid-cols-[1fr_auto] lg:items-end">
        <div className="flex gap-5">
          <span className={`grid size-16 shrink-0 place-items-center rounded-2xl bg-gradient-to-br ${actor.gradient} text-white shadow-xl shadow-violet-950/50`}>
            <actor.icon className="size-8" />
          </span>
          <div>
            <p className="eyebrow">{actor.kind === "primary" ? "Primary actor · uses the application" : "Secondary actor · confirms through a link"}</p>
            <h1 className="mt-1 text-4xl font-extrabold text-white md:text-5xl">{actor.name}</h1>
            <p className="mt-3 max-w-2xl text-lg text-slate-300">{actor.tagline}</p>
          </div>
        </div>
        {actor.kind === "primary" ? (
          <a href={LOGIN_URL} className="btn-primary px-6 py-3 text-base"><LogIn className="size-5" /> Log in as {actor.name.toLowerCase()}</a>
        ) : (
          <a href="#demo" className="btn-primary px-6 py-3 text-base"><Mail className="size-5" /> Try their link page</a>
        )}
      </header>

      <div className="card mt-8 flex gap-3 p-5 text-slate-300">
        <span className="font-semibold text-white">Access:</span> {actor.access}
      </div>

      <section className="mt-12">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h2 className="text-2xl font-bold text-white">What the {actor.name.toLowerCase()} does</h2>
          <button onClick={() => setOpen(allOpen ? null : -1)} className="btn-ghost">{allOpen ? "Close all" : "Open all"}</button>
        </div>
        <ul className="mt-6 space-y-3">
          {actor.features.map((f, i) => {
            const isOpen = allOpen || open === i;
            return (
              <li key={f.title} className="card overflow-hidden">
                <button onClick={() => setOpen(isOpen && !allOpen ? null : i)} aria-expanded={isOpen} className="flex w-full cursor-pointer items-center gap-4 p-5 text-left hover:bg-white/[0.03]">
                  <span className="shrink-0 rounded-md bg-violet-500/15 px-2 py-0.5 font-mono text-xs text-violet-200">{f.ref}</span>
                  <span className="flex-1">
                    <span className="block font-semibold text-white">{f.title}</span>
                    <span className="block text-sm text-slate-400">{f.description}</span>
                  </span>
                  <ChevronDown className={`size-5 shrink-0 text-slate-400 transition ${isOpen ? "rotate-180" : ""}`} />
                </button>
                {isOpen && (
                  <div className="border-t border-white/10 px-5 py-5">
                    <ol className="space-y-2">
                      {f.steps.map((s, n) => (
                        <li key={s} className="flex gap-3 text-slate-300">
                          <span className="grid size-6 shrink-0 place-items-center rounded-full bg-gradient-to-br from-violet-500 to-blue-600 text-xs font-bold text-white">{n + 1}</span>
                          {s}
                        </li>
                      ))}
                    </ol>
                    {f.path && (
                      <a href={appLink(f.path)} className="btn-ghost mt-5">Open this page in the application <ExternalLink className="size-4" /></a>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </section>

      {actor.confirmation && (
        <section id="demo" className="mt-16 grid scroll-mt-32 gap-8 lg:grid-cols-[1fr_1.2fr] lg:items-start">
          <div>
            <p className="eyebrow">Their personal link</p>
            <h2 className="mt-2 text-2xl font-bold text-white">The page the {actor.name.toLowerCase()} opens</h2>
            <p className="mt-3 text-slate-400">
              No account and no password: the link in their email or SMS opens a simple page, readable on a phone. It is valid 7 days and the first answer is final.
              Try it here: the buttons work, but nothing is sent to the application.
            </p>
          </div>
          <ConfirmationDemo key={actor.id} actor={actor} />
        </section>
      )}

      <nav className="mt-16 flex flex-wrap justify-between gap-3 border-t border-white/10 pt-8" aria-label="Other actors">
        <a href="#/" className="btn-ghost"><ArrowLeft className="size-4" /> All actors</a>
        <a href={actorHref(next.id)} className="btn-primary">Next: {next.name} <next.icon className="size-4" /></a>
      </nav>
    </main>
  );
}
