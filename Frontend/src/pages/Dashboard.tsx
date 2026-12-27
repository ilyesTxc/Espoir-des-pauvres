import { Bell, Gift, PackageOpen, Truck } from "lucide-react";
import { Link } from "react-router";
import { useApi } from "../api/hooks";
import { usePoll } from "../api/usePoll";
import type { Dashboard as Counts } from "../api/types";
import { ButtonLink } from "../components/ui/Button";
import { QueryView } from "../components/ui/feedback";
import { PageHeader } from "../components/ui/layout";

const TILES = [
  { key: "offers", label: "Offers to process", to: "/app/offers", icon: Gift },
  { key: "redistributions", label: "Waiting for confirmation", to: "/app/redistributions", icon: Truck },
  { key: "stock", label: "Items in stock", to: "/app/stock", icon: PackageOpen },
  { key: "unread", label: "Unread notifications", to: "/app/notifications", icon: Bell },
] as const;

export function Dashboard() {
  const counts = useApi<Counts>("dashboard/");
  usePoll("dashboard/");
  return (
    <>
      <PageHeader title="Dashboard">
        <ButtonLink to="/app/offers/new" variant="primary">New offer</ButtonLink>
        <ButtonLink to="/app/search">Search the stock</ButtonLink>
      </PageHeader>
      <QueryView query={counts}>
        {(data) => (
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {TILES.map(({ key, label, to, icon: Icon }) => (
              <li key={key}>
                <Link to={to} className="flex h-full flex-col gap-2 rounded-xl border border-line bg-surface p-5 hover:border-primary">
                  <Icon aria-hidden className="size-6 text-primary" />
                  <span className="text-4xl font-bold">{data[key]}</span>
                  <span className="text-muted">{label}</span>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </QueryView>
    </>
  );
}
