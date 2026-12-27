import { renderHook, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { Providers } from "../Root";
import { server, url } from "../test/server";
import { useApi } from "./hooks";

const read = (first: string) =>
  renderHook(({ path }) => useApi<{ name: string }>(path), { wrapper: Providers, initialProps: { path: first } });

describe("useApi", () => {
  it("keeps the previous page of a list, never the data of another record", async () => {
    server.use(
      http.get(url("offers/"), () => HttpResponse.json({ name: "list" })),
      http.get(url("offers/A/"), () => HttpResponse.json({ name: "A" })),
      http.get(url("offers/B/"), () => HttpResponse.json({ name: "B" })),
    );
    const list = read("offers/?page=1");
    await waitFor(() => expect(list.result.current.data).toBeDefined());
    list.rerender({ path: "offers/?page=2" });
    expect(list.result.current.data).toEqual({ name: "list" });

    const sheet = read("offers/A/");
    await waitFor(() => expect(sheet.result.current.data).toEqual({ name: "A" }));
    sheet.rerender({ path: "offers/B/" });
    expect(sheet.result.current.data).toBeUndefined();
    await waitFor(() => expect(sheet.result.current.data).toEqual({ name: "B" }));
  });
});
