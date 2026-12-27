const DATE = new Intl.DateTimeFormat("en-GB", { dateStyle: "short", timeZone: "Africa/Tunis" });
const TIME = new Intl.DateTimeFormat("en-GB", { timeStyle: "short", timeZone: "Africa/Tunis" });

function parse(value: string | null | undefined) {
  if (!value) return null;
  const date = /^\d{4}-\d{2}-\d{2}$/.test(value)
    ? new Date(`${value}T12:00:00Z`)
    : new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDate(value: string | null | undefined) {
  const date = parse(value);
  return date ? DATE.format(date) : "—";
}

export function formatDateTime(value: string | null | undefined) {
  const date = parse(value);
  return date ? `${DATE.format(date)} ${TIME.format(date)}` : "—";
}
