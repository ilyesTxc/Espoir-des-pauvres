import { ArrowRight, ExternalLink, LogIn, Sparkles } from "lucide-react";
import CopyButton from "../components/CopyButton";
import Lifecycle from "../components/Lifecycle";
import { accounts, actors, appLink, guarantees, LOGIN_URL, modules, problems } from "../data";
import { actorHref, goToSection } from "../router";

export default function Home() {
  return (
    <>
      {/* 1. the business first */}
      <section id="top" className="relative overflow-hidden">
        <div aria-hidden className="pointer-events-none absolute -top-40 left-1/2 h-[520px] w-[900px] -translate-x-1/2 rounded-full bg-gradient-to-r from-violet-700/40 via-indigo-600/30 to-blue-600/40 blur-3xl" />
        <div className="relative mx-auto max-w-7xl px-5 pt-20 pb-16 md:pt-28">
          <p className="inline-flex items-center gap-2 rounded-full border border-violet-400/30 bg-violet-500/10 px-3 py-1 text-sm text-violet-200">
            <Sparkles className="size-4" /> A Tunisian charity, now without paper
          </p>
          <h1 className="mt-6 max-w-4xl text-4xl font-extrabold tracking-tight text-white md:text-6xl">
            Every donation, <span className="gradient-text">tracked from the donor to the family</span> who needs it.
          </h1>
          <p className="mt-6 max-w-2xl text-lg text-slate-300">
            L'espoir des Pauvres collects furniture, appliances and household goods and gives them to people in difficulty.
            Its web application records every offer, keeps the stock up to date and proves each step with a double verification.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <a href={LOGIN_URL} className="btn-primary px-6 py-3 text-base"><LogIn className="size-5" /> Log in to the application</a>
            <button onClick={() => goToSection("how")} className="btn-ghost px-6 py-3 text-base">See how it works <ArrowRight className="size-5" /></button>
          </div>
          <dl className="mt-14 grid max-w-3xl grid-cols-3 gap-4">
            {[["7", "actors"], ["5", "modules"], ["7 days", "to confirm a link"]].map(([n, l]) => (
              <div key={l} className="card px-4 py-3">
                <dt className="text-sm text-slate-400">{l}</dt>
                <dd className="gradient-text text-2xl font-bold md:text-3xl">{n}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <main className="mx-auto max-w-7xl space-y-24 px-5">
        {/* 2. what the association does and the problem */}
        <section id="about" className="scroll-mt-32">
          <p className="eyebrow">The association</p>
          <h2 className="mt-2 text-3xl font-bold text-white md:text-4xl">Helping people in difficulty with the goods others give</h2>
          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <div className="card space-y-4 p-6 text-slate-300">
              <p><strong className="text-white">What it does:</strong> it receives offers of donated household items (furniture, cutlery, appliances…), decides whether to accept each one, stores the accepted items and gives them to those who ask.</p>
              <p><strong className="text-white">How it ran before:</strong> one paper tracking sheet per item. The application mirrors those sheets, so members with basic office skills find the same steps on screen.</p>
            </div>
            <div className="grid gap-4">
              {problems.map((p) => (
                <div key={p.title} className="card flex gap-4 p-5">
                  <span className="mt-1 size-2.5 shrink-0 rounded-full bg-gradient-to-r from-violet-400 to-blue-400" />
                  <div><p className="font-semibold text-white">{p.title}</p><p className="text-sm text-slate-400">{p.text}</p></div>
                </div>
              ))}
            </div>
          </div>
          <div className="mt-6 grid gap-4 md:grid-cols-3">
            {guarantees.map((g) => (
              <div key={g.title} className="card p-6">
                <g.icon className="size-7 text-violet-300" />
                <p className="mt-3 font-semibold text-white">{g.title}</p>
                <p className="mt-1 text-sm text-slate-400">{g.text}</p>
              </div>
            ))}
          </div>
        </section>

        {/* 3. how an offer goes */}
        <section id="how" className="scroll-mt-32">
          <p className="eyebrow">How it works</p>
          <h2 className="mt-2 text-3xl font-bold text-white md:text-4xl">Double verification, step by step</h2>
          <p className="mt-3 max-w-3xl text-slate-400">An order becomes real only when the member <em>and</em> the party concerned both confirm it. Click the states or the arrows to follow an offer.</p>
          <div className="mt-8"><Lifecycle /></div>
        </section>

        {/* 4. the actors */}
        <section id="actors" className="scroll-mt-32">
          <p className="eyebrow">Who uses it</p>
          <h2 className="mt-2 text-3xl font-bold text-white md:text-4xl">Seven actors, each with their own part</h2>
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {actors.map((a) => (
              <a key={a.id} href={actorHref(a.id)} className="card group p-5 transition hover:-translate-y-1 hover:border-violet-400/50">
                <span className={`grid size-11 place-items-center rounded-xl bg-gradient-to-br ${a.gradient} text-white`}><a.icon className="size-5" /></span>
                <p className="mt-4 flex items-center gap-2 font-semibold text-white">{a.name} <ArrowRight className="size-4 opacity-0 transition group-hover:translate-x-1 group-hover:opacity-100" /></p>
                <p className="mt-1 text-sm text-slate-400">{a.tagline}</p>
                <p className="mt-3 text-xs font-semibold uppercase tracking-wider text-violet-300">{a.kind === "primary" ? "Logs in" : "Confirms by link"} · {a.features.length} functions</p>
              </a>
            ))}
          </div>
        </section>

        {/* 5. modules */}
        <section id="modules" className="scroll-mt-32">
          <p className="eyebrow">The application</p>
          <h2 className="mt-2 text-3xl font-bold text-white md:text-4xl">Five modules for the daily work</h2>
          <div className="mt-8 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {modules.map((m) => (
              <a key={m.name} href={appLink(m.path)} className="card group p-6 transition hover:border-blue-400/50">
                <m.icon className="size-7 text-blue-300" />
                <p className="mt-3 flex items-center gap-2 font-semibold text-white">{m.name} <ExternalLink className="size-3.5 text-slate-500 group-hover:text-blue-300" /></p>
                <p className="mt-1 text-sm text-slate-400">{m.text}</p>
              </a>
            ))}
          </div>
        </section>

        {/* 6. try it */}
        <section id="try" className="scroll-mt-32">
          <div className="relative overflow-hidden rounded-3xl border border-violet-400/20 bg-gradient-to-br from-violet-900/60 via-indigo-900/50 to-blue-900/60 p-8 md:p-12">
            <h2 className="text-3xl font-bold text-white">Try the application</h2>
            <p className="mt-2 max-w-2xl text-slate-300">
              Start it from <code className="rounded bg-black/30 px-1.5 py-0.5 text-violet-200">Backend/</code> with <code className="rounded bg-black/30 px-1.5 py-0.5 text-violet-200">./run_demo.sh</code>, then log in with a demo account.
            </p>
            <div className="mt-6 grid gap-4 md:grid-cols-2">
              {accounts.map((a) => (
                <div key={a.username} className="rounded-2xl border border-white/10 bg-black/20 p-5">
                  <p className="font-semibold text-white">{a.role}</p>
                  <p className="mt-2 flex items-center gap-1 font-mono text-sm text-slate-300">username: <span className="text-violet-200">{a.username}</span><CopyButton value={a.username} label="username" /></p>
                  <p className="flex items-center gap-1 font-mono text-sm text-slate-300">password: <span className="text-violet-200">{a.password}</span><CopyButton value={a.password} label="password" /></p>
                </div>
              ))}
            </div>
            <a href={LOGIN_URL} className="btn-primary mt-8 px-6 py-3 text-base"><LogIn className="size-5" /> Go to the login page</a>
          </div>
        </section>
      </main>
    </>
  );
}
