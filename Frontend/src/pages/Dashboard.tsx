import { Bell, Gift, PackageOpen, Truck } from "lucide-react";
import { Link } from "react-router";
import { useApi } from "../api/hooks";
import { usePoll } from "../api/usePoll";
import type { Dashboard as Counts, Monthly } from "../api/types";
import { ButtonLink } from "../components/ui/Button";
import { QueryView } from "../components/ui/feedback";
import { Card, PageHeader } from "../components/ui/layout";
import { MonthlyChart } from "../components/ui/MonthlyChart";
import { useCountUp } from "../lib/useCountUp";

const TILES = [
  { key: "offers", label: "Offers to process", to: "/app/offers", icon: Gift },
  { key: "redistributions", label: "Waiting for confirmation", to: "/app/redistributions?status=AWAITING_CONFIRMATION", icon: Truck },
  { key: "stock", label: "Items in stock", to: "/app/stock", icon: PackageOpen },
  { key: "unread", label: "Unread notifications", to: "/app/notifications", icon: Bell },
] as const;

function Tile({ value, label, to, icon: Icon }: { value: number; label: string; to: string; icon: typeof Gift }) {
  const shown = useCountUp(value);
  return (
    <Link to={to} className="flex h-full flex-col gap-2 rounded-xl border border-line bg-surface p-5 transition-colors hover:border-primary">
      <Icon aria-hidden className="size-6 text-primary" />
      <span className="text-4xl font-bold tabular-nums">{shown}</span>
      <span className="text-muted">{label}</span>
    </Link>
  );
}

export function Dashboard() {
  const counts = useApi<Counts>("dashboard/");
  usePoll("dashboard/");
  const monthly = useApi<Monthly>("statistics/monthly/");
  return (
    <>
      <PageHeader title="Dashboard">
        <ButtonLink to="/app/offers/new" variant="primary">New offer</ButtonLink>
        <ButtonLink to="/app/search">Search the stock</ButtonLink>
      </PageHeader>
      <QueryView query={counts}>
        {(data) => (
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {TILES.map(({ key, ...tile }) => (
              <li key={key}>
                <Tile value={data[key]} {...tile} />
              </li>
            ))}
          </ul>
        )}
      </QueryView>
      <QueryView query={monthly}>
        {(data) => (
          <Card title={`Month by month in ${data.year}`}>
            <MonthlyChart months={data.months} />
          </Card>
        )}
      </QueryView>
    </>
  );
}
