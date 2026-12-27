import { ArrowUp, Heart } from "lucide-react";
import { actors, LOGIN_URL } from "../data";
import { actorHref, goToSection } from "../router";

export default function Footer() {
  return (
    <footer className="mt-24 border-t border-white/10 bg-slate-950">
      <div className="mx-auto grid max-w-7xl gap-10 px-5 py-12 md:grid-cols-3">
        <div>
          <p className="flex items-center gap-2 font-bold text-white"><Heart className="size-5 text-violet-400" /> L'espoir des Pauvres</p>
          <p className="mt-3 text-sm text-slate-400">A Tunisian charity that gives furniture and household goods to people in need. Génie Logiciel course project.</p>
        </div>
        <div>
          <p className="eyebrow">Actors</p>
          <ul className="mt-3 grid grid-cols-2 gap-2 text-sm">
            {actors.map((a) => (
              <li key={a.id}><a href={actorHref(a.id)} className="text-slate-300 hover:text-white">{a.name}</a></li>
            ))}
          </ul>
        </div>
        <div>
          <p className="eyebrow">Application</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <a href={LOGIN_URL} className="btn-primary">Log in</a>
            <button onClick={() => goToSection("top")} className="btn-ghost"><ArrowUp className="size-4" /> Back to top</button>
          </div>
        </div>
      </div>
    </footer>
  );
}
