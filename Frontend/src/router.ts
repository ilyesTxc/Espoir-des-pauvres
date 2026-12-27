import { useEffect, useState } from "react";

/** A tiny hash router: "#/" is the home page, "#/actors/<id>" an actor page. */
export type Route = { page: "home" } | { page: "actor"; id: string };

function parse(hash: string): Route {
  const match = hash.match(/^#\/actors\/([\w-]+)/);
  return match ? { page: "actor", id: match[1] } : { page: "home" };
}

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parse(window.location.hash));
  useEffect(() => {
    const onChange = () => {
      setRoute(parse(window.location.hash));
      window.scrollTo({ top: 0 });
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}

export const actorHref = (id: string) => `#/actors/${id}`;

/** Go to a section of the home page (from any page). */
export function goToSection(id: string) {
  const scroll = () => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
  if (parse(window.location.hash).page === "home") {
    scroll();
  } else {
    window.location.hash = "#/";
    setTimeout(scroll, 60);
  }
}
