import { describe, expect, it } from "vitest";
import {
  addDays,
  calendarRangeISO,
  fromDateInputValue,
  mondayBasedWeekday,
  monthGridCells,
  startOfWeekMonday,
  toDateInputValue,
} from "./appointment-calendar";

describe("mondayBasedWeekday", () => {
  it("treats Monday as 0", () => {
    expect(mondayBasedWeekday(new Date(2025, 0, 6))).toBe(0); // Mon Jan 6 2025
  });
  it("treats Sunday as 6", () => {
    expect(mondayBasedWeekday(new Date(2025, 0, 5))).toBe(6); // Sun Jan 5 2025
  });
});

describe("startOfWeekMonday", () => {
  it("returns Monday of the same week for a Wednesday", () => {
    const wed = new Date(2025, 0, 8); // Wed Jan 8 2025
    const mon = startOfWeekMonday(wed);
    expect(mon.getDay()).toBe(1);
    expect(mon.getDate()).toBe(6);
  });
});

describe("toDateInputValue / fromDateInputValue", () => {
  it("round-trips local YYYY-MM-DD", () => {
    const d = new Date(2025, 5, 15, 14, 30, 0);
    const s = toDateInputValue(d);
    expect(s).toBe("2025-06-15");
    const back = fromDateInputValue(s);
    expect(back).not.toBeNull();
    expect(back!.getFullYear()).toBe(2025);
    expect(back!.getMonth()).toBe(5);
    expect(back!.getDate()).toBe(15);
  });

  it("rejects invalid date strings", () => {
    expect(fromDateInputValue("")).toBeNull();
    expect(fromDateInputValue("2025-02-30")).toBeNull();
    expect(fromDateInputValue("not-a-date")).toBeNull();
  });
});

describe("calendarRangeISO", () => {
  it("covers a single local day in day mode", () => {
    const anchor = new Date(2025, 5, 15, 14, 30, 0);
    const { from, to } = calendarRangeISO(anchor, "day");
    expect(new Date(from).getDate()).toBe(15);
    expect(new Date(to).getDate()).toBe(15);
    expect(new Date(from).getTime()).toBeLessThan(new Date(to).getTime());
  });
});

describe("monthGridCells", () => {
  it("returns 42 cells", () => {
    const cells = monthGridCells(new Date(2025, 0, 15));
    expect(cells).toHaveLength(42);
  });
});

describe("addDays", () => {
  it("shifts calendar date", () => {
    const d = new Date(2025, 0, 10);
    const n = addDays(d, 5);
    expect(n.getDate()).toBe(15);
  });
});
