import { describe, expect, it } from "vitest";
import { formatDate, formatDateTime } from "./format";

describe("date formatting", () => {
  it("formats date-only values without shifting their calendar day", () => {
    expect(formatDate("2026-03-02")).toBe("02/03/2026");
  });

  it("formats timestamps and shows a dash for absent or invalid values", () => {
    expect(formatDateTime("2026-03-02T10:00:00+01:00")).toBe("02/03/2026 10:00");
    expect(formatDate(null)).toBe("—");
    expect(formatDateTime("not a date")).toBe("—");
  });
});
