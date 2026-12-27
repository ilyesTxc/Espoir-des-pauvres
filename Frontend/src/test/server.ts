/** The API, mocked with MSW. A test replaces what it needs with server.use(...). */
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";

export const url = (path: string) => `*/api/${path}`;

export const me = { username: "sami", name: "Sami Ben Ali", is_admin: false, unread: 2 };

export const server = setupServer(
  http.get(url("public/figures/"), () => HttpResponse.json({ year: 2026, offers: 0, redistributed: 0 })),
  http.get(url("me/"), () => HttpResponse.json(me)),
  http.get(url("csrf/"), () => HttpResponse.json({})),
  http.get(url("dashboard/"), () => HttpResponse.json({ offers: 3, redistributions: 1, stock: 120, unread: 2 })),
  http.get(url("statistics/monthly/"), () =>
    HttpResponse.json({ year: 2026, months: [{ month: 1, name: "January", offers: 4, redistributed: 2 }] }),
  ),
);

export const failure = (status: number, error: string, fields: Record<string, string[]> = {}) =>
  HttpResponse.json({ error, fields }, { status });
