import type { PlanPreview } from "../api/plan";

// Plan dates are calendar dates, so they are read and written as UTC: the browser's time zone
// must not move them to another day.
const DAY = new Intl.DateTimeFormat("en-GB", {
  weekday: "long",
  day: "numeric",
  month: "long",
  timeZone: "UTC",
});
const ONE_DAY = 24 * 60 * 60 * 1000;

export function formatDate(isoDate: string): string {
  return DAY.format(new Date(isoDate));
}

/** Every date from `start` to `end`, both included. */
export function datesInRange({ start, end }: PlanPreview["range"]): string[] {
  const dates: string[] = [];
  for (let time = Date.parse(start); time <= Date.parse(end); time += ONE_DAY) {
    dates.push(new Date(time).toISOString().slice(0, 10));
  }
  return dates;
}
