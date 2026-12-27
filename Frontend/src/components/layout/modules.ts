import { Bell, ChartColumn, Gift, KeyRound, LayoutDashboard, PackageOpen, Search, Settings, Truck } from "lucide-react";

/** The pages of the menu and of the command palette. */
export const MODULES = [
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
