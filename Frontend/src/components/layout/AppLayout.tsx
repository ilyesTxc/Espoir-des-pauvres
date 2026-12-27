import { Bell, ChartColumn, CircleHelp, Gift, LayoutDashboard, LogOut, Menu, PackageOpen, PanelLeftClose, PanelLeftOpen, Search, Settings, Truck, X, KeyRound } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import type { Me } from "../../api/types";
import { usePoll } from "../../api/usePoll";
import { Button } from "../ui/Button";

const MODULES = [
  { to: "/app/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/app/offers", label: "Offers", icon: Gift },
  { to: "/app/stock", label: "Stock", icon: PackageOpen },
  { to: "/app/search", label: "Search", icon: Search },
  { to: "/app/redistributions", label: "Redistributions", icon: Truck },
  { to: "/app/statistics", label: "Statistics", icon: ChartColumn },
  { to: "/app/notifications", label: "Notifications", icon: Bell },
  { to: "/app/administration", label: "Administration", icon: Settings, admin: true },
  { to: "/app/password", label: "Change my password", icon: KeyRound },
];

function Modules({ me, collapsed }: { me: Me; collapsed: boolean }) {
  return (
    <nav aria-label="Modules">
      <ul className="flex flex-col gap-1">
        {MODULES.filter((module) => !module.admin || me.is_admin).map(({ to, label, icon: Icon }) => (
          <li key={to}>
            <NavLink
              to={to}
              title={collapsed ? label : undefined}
              className={({ isActive }) =>
                `flex min-h-11 items-center gap-3 rounded-lg px-3 ${isActive ? "bg-primary font-semibold text-on-primary" : "hover:bg-surface-2"}`
              }
            >
              <Icon aria-hidden className="size-5 shrink-0" />
              <span className={collapsed ? "sr-only" : ""}>{label}</span>
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export function AppLayout({ me, onLogout }: { me: Me; onLogout: () => void }) {
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  usePoll("me/");
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const previous = useRef(pathname);

  useEffect(() => {
    if (previous.current === pathname) return;
    previous.current = pathname;
    dialog.current?.close(); // first: the page behind an open modal cannot be focused
    setDrawer(false);
    main.current?.focus(); // keyboard and screen reader users start at the new page
  }, [pathname]);

  useEffect(() => {
    if (drawer) dialog.current?.showModal();
    else dialog.current?.close();
  }, [drawer]);

  return (
    <div className="flex min-h-screen">
      <a href="#content" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:p-3">
        Skip to the content
      </a>
      <aside className={`sticky top-0 hidden h-screen shrink-0 flex-col gap-4 overflow-y-auto border-r border-line bg-surface p-3 md:flex ${collapsed ? "w-[4.5rem]" : "w-64"}`}>
        <p className={`px-3 pt-2 font-bold text-primary ${collapsed ? "sr-only" : ""}`}>L'espoir des Pauvres</p>
        <Modules me={me} collapsed={collapsed} />
        <Button className="mt-auto" onClick={() => setCollapsed(!collapsed)} aria-expanded={!collapsed}>
          {collapsed ? <PanelLeftOpen aria-hidden className="size-5" /> : <PanelLeftClose aria-hidden className="size-5" />}
          <span className={collapsed ? "sr-only" : ""}>{collapsed ? "Expand the menu" : "Collapse the menu"}</span>
        </Button>
      </aside>
      <dialog ref={dialog} onClose={() => setDrawer(false)} aria-label="Menu" className="m-0 h-full max-h-none w-72 max-w-[85vw] bg-surface p-3 text-text backdrop:bg-black/60 md:hidden">
        {drawer && (
          <div className="flex flex-col gap-4">
            <Button onClick={() => setDrawer(false)}>
              <X aria-hidden className="size-5" /> Close the menu
            </Button>
            <Modules me={me} collapsed={false} />
          </div>
        )}
      </dialog>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-2 border-b border-line bg-surface px-3 py-2 sm:px-6">
          <Button className="md:hidden" onClick={() => setDrawer(true)} aria-label="Open the menu">
            <Menu aria-hidden className="size-5" />
          </Button>
          <p className="ml-auto min-w-0 truncate font-semibold">{me.name}</p>
          <Link to="/app/help" aria-label="Help" className="flex size-11 items-center justify-center rounded-lg hover:bg-surface-2">
            <CircleHelp aria-hidden className="size-5" />
          </Link>
          <Link to="/app/notifications" className="relative flex size-11 items-center justify-center rounded-lg hover:bg-surface-2" aria-label={`Notifications: ${me.unread} unread`}>
            <Bell aria-hidden className="size-5" />
            {/* Read out when it changes by itself. */}
            <span className="sr-only" aria-live="polite">{`${me.unread} unread notifications`}</span>
            {me.unread > 0 && (
              <span aria-hidden className="absolute top-0 right-0 min-w-5 rounded-full bg-danger px-1 text-center text-xs font-bold text-surface">
                {me.unread > 99 ? "99+" : me.unread}
              </span>
            )}
          </Link>
          <Button onClick={onLogout}>
            <LogOut aria-hidden className="size-4" /> <span className="sr-only sm:not-sr-only">Log out</span>
          </Button>
        </header>
        <main id="content" ref={main} tabIndex={-1} className="mx-auto flex w-full max-w-6xl flex-col gap-6 p-3 outline-none sm:p-6">
          {/* Keyed by the address: each page fades in. A change of filter or page does not. */}
          <div key={pathname} className="page-enter flex min-w-0 flex-col gap-6">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
