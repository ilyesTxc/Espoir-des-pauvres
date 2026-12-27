import { NavLink } from "react-router";

const SECTIONS = [
  { to: "/app/administration", label: "Accounts" },
  { to: "/app/administration/reference", label: "Reference data" },
  { to: "/app/administration/annual-report", label: "Annual report" },
  { to: "/app/administration/backups", label: "Backup and restore" },
];

export function AdminNav() {
  return (
    <nav aria-label="Administration">
      <ul className="flex flex-wrap gap-2">
        {SECTIONS.map((section) => (
          <li key={section.to}>
            <NavLink
              to={section.to}
              end={section.to === "/app/administration"}
              className={({ isActive }) => `flex min-h-11 items-center rounded-lg border px-4 ${isActive ? "border-primary font-semibold text-primary" : "border-line"}`}
            >
              {section.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  );
}
