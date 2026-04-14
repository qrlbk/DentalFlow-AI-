/** Local calendar boundaries for appointment API (from_date / to_date). */

export type CalendarGranularity = "month" | "week" | "day";

/** Monday=0 … Sunday=6 (ISO-style week start Monday). */
export function mondayBasedWeekday(d: Date): number {
  return (d.getDay() + 6) % 7;
}

export function startOfLocalDay(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate(), 0, 0, 0, 0);
}

export function endOfLocalDay(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate(), 23, 59, 59, 999);
}

export function startOfWeekMonday(anchor: Date): Date {
  const s = startOfLocalDay(anchor);
  const diff = mondayBasedWeekday(s);
  s.setDate(s.getDate() - diff);
  return s;
}

export function endOfWeekMonday(anchor: Date): Date {
  const start = startOfWeekMonday(anchor);
  const e = new Date(start);
  e.setDate(e.getDate() + 6);
  e.setHours(23, 59, 59, 999);
  return e;
}

export function startOfMonth(anchor: Date): Date {
  return new Date(anchor.getFullYear(), anchor.getMonth(), 1, 0, 0, 0, 0);
}

export function endOfMonth(anchor: Date): Date {
  return new Date(anchor.getFullYear(), anchor.getMonth() + 1, 0, 23, 59, 59, 999);
}

export function calendarRangeISO(anchor: Date, mode: CalendarGranularity): { from: string; to: string } {
  let from: Date;
  let to: Date;
  if (mode === "day") {
    from = startOfLocalDay(anchor);
    to = endOfLocalDay(anchor);
  } else if (mode === "week") {
    from = startOfWeekMonday(anchor);
    to = endOfWeekMonday(anchor);
  } else {
    from = startOfMonth(anchor);
    to = endOfMonth(anchor);
  }
  return { from: from.toISOString(), to: to.toISOString() };
}

/** First cell (Monday) of the 6-row month grid containing `anchor`'s month. */
export function monthGridStart(anchor: Date): Date {
  const first = startOfMonth(anchor);
  const pad = mondayBasedWeekday(first);
  const start = new Date(first);
  start.setDate(first.getDate() - pad);
  start.setHours(0, 0, 0, 0);
  return start;
}

/** 42 cells (6×7) for month view. */
export function monthGridCells(anchor: Date): Date[] {
  const start = monthGridStart(anchor);
  const cells: Date[] = [];
  for (let i = 0; i < 42; i++) {
    const d = new Date(start);
    d.setDate(start.getDate() + i);
    cells.push(d);
  }
  return cells;
}

export function addMonths(d: Date, delta: number): Date {
  const x = new Date(d);
  x.setMonth(x.getMonth() + delta);
  return x;
}

export function addWeeks(d: Date, delta: number): Date {
  const x = new Date(d);
  x.setDate(x.getDate() + 7 * delta);
  return x;
}

export function addDays(d: Date, delta: number): Date {
  const x = new Date(d);
  x.setDate(x.getDate() + delta);
  return x;
}

export function isSameLocalDay(a: Date, b: Date): boolean {
  return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
}

export function isSameMonth(a: Date, b: Date): boolean {
  return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth();
}

/** `YYYY-MM-DD` in local timezone for `<input type="date" />`. */
export function toDateInputValue(d: Date): string {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

/** Parse `YYYY-MM-DD` as local midnight. */
export function fromDateInputValue(s: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s.trim())) return null;
  const [y, m, d] = s.split("-").map(Number);
  if (!y || m < 1 || m > 12 || d < 1 || d > 31) return null;
  const dt = new Date(y, m - 1, d, 0, 0, 0, 0);
  if (dt.getFullYear() !== y || dt.getMonth() !== m - 1 || dt.getDate() !== d) return null;
  return dt;
}
