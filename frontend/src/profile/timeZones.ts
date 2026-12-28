export function browserTimeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone;
}

/** The browser's list can leave out the zone it detects (UTC, or an older name). */
export function timeZoneOptions(detected: string): string[] {
  const zones = Intl.supportedValuesOf("timeZone");
  return zones.includes(detected) ? zones : [detected, ...zones];
}
