import { Heart, LogIn, Menu, X } from "lucide-react";
import { useState } from "react";
import { actors, LOGIN_URL } from "../data";
import { actorHref, goToSection, type Route } from "../router";

export default function Navbar({ route }: { route: Route }) {
  const [open, setOpen] = useState(false);
  const current = route.page === "actor" ? route.id : null;
  const close = () => setOpen(false);

  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-slate-950/80 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-3">
        <a href="#/" onClick={close} className="flex items-center gap-2.5 font-bold text-white">
          <span className="grid size-9 place-items-center rounded-xl bg-gradient-to-br from-violet-500 to-blue-600 shadow-lg shadow-violet-900/50">
            <Heart className="size-5" />
          </span>
          L'espoir des Pauvres
        </a>
        <nav className="hidden items-center gap-1 md:flex" aria-label="Sections">
          {[
            ["about", "The association"],
            ["how", "How it works"],
            ["modules", "Modules"],
            ["try", "Try it"],
          ].map(([id, label]) => (
            <button key={id} onClick={() => goToSection(id)} className="cursor-pointer rounded-lg px-3 py-2 text-sm font-medium text-slate-300 hover:bg-white/5 hover:text-white">
              {label}
            </button>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <a href={LOGIN_URL} className="btn-primary">
            <LogIn className="size-4" /> Log in
          </a>
          <button onClick={() => setOpen(!open)} className="btn-ghost px-3 md:hidden" aria-expanded={open} aria-label="Menu">
            {open ? <X className="size-5" /> : <Menu className="size-5" />}
          </button>
        </div>
      </div>

      {/* the actors, each with their own page */}
      <div className="border-t border-white/5">
        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-5 py-2" aria-label="Actors">
          <span className="mr-2 hidden shrink-0 self-center text-xs font-semibold uppercase tracking-wider text-slate-500 lg:block">Actors</span>
          {actors.map((a) => {
            const active = a.id === current;
            return (
              <a
                key={a.id}
                href={actorHref(a.id)}
                onClick={close}
                aria-current={active ? "page" : undefined}
                className={`flex shrink-0 items-center gap-2 rounded-full px-3.5 py-1.5 text-sm font-medium transition ${
                  active ? `bg-gradient-to-r ${a.gradient} text-white shadow-md` : "text-slate-300 hover:bg-white/10 hover:text-white"
                }`}
              >
                <a.icon className="size-4" />
                {a.name}
              </a>
            );
          })}
        </nav>
      </div>

      {open && (
        <nav className="border-t border-white/10 px-5 py-3 md:hidden" aria-label="Sections">
          {[
            ["about", "The association"],
            ["how", "How it works"],
            ["modules", "Modules"],
            ["try", "Try it"],
          ].map(([id, label]) => (
            <button key={id} onClick={() => { close(); goToSection(id); }} className="block w-full cursor-pointer rounded-lg px-3 py-2.5 text-left text-slate-200 hover:bg-white/5">
              {label}
            </button>
          ))}
        </nav>
      )}
    </header>
  );
}
