import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";
import { Providers } from "../../Root";
import { failure, server, url } from "../../test/server";
import { DownloadLink } from "./Button";

const show = () =>
  render(
    <Providers>
      <DownloadLink href="/api/stock/pdf/">Print</DownloadLink>
    </Providers>,
  );

describe("download link", () => {
  it("saves the file under the name of the server", async () => {
    server.use(http.get(url("stock/pdf/"), () => new HttpResponse("%PDF", { headers: { "Content-Disposition": 'attachment; filename="stock.pdf"' } })));
    URL.createObjectURL = vi.fn(() => "blob:x");
    URL.revokeObjectURL = vi.fn();
    const saved: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      if (this.download) saved.push(this.download);
    });
    show();
    await userEvent.click(screen.getByRole("link", { name: "Print" }));
    await vi.waitFor(() => expect(saved).toEqual(["stock.pdf"]));
    vi.restoreAllMocks();
  });

  it("shows the refusal instead of saving it as a file", async () => {
    server.use(http.get(url("stock/pdf/"), () => failure(409, "This backup file is missing or damaged.")));
    show();
    await userEvent.click(screen.getByRole("link", { name: "Print" }));
    expect(await screen.findByText("This backup file is missing or damaged.")).toBeInTheDocument();
  });
});
