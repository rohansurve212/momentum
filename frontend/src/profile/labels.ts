// Mirrors the label cleaning in backend/app/schemas/onboarding.py, which stays the source of
// truth: this only lets the screen offer a built-in, or skip a duplicate, before saving.
import { ACTIVITIES } from "./options";

/** NFC, with ordinary spaces trimmed and collapsed. Tabs are left for the backend to reject. */
export function cleanLabel(label: string): string {
  return label
    .normalize("NFC")
    .split(" ")
    .filter((part) => part !== "")
    .join(" ");
}

// Stands in for Python's str.casefold(). One character at a time, so Greek sigma does not
// depend on its position; dotless i is kept, because casefold does not turn it into "i".
function foldCharacter(char: string): string {
  return char === "ı" ? char : char.toLowerCase().toUpperCase().toLowerCase();
}

export function foldCase(label: string): string {
  return Array.from(label, foldCharacter).join("");
}

/** The key of the built-in whose key or label matches, ignoring case. */
export function builtInFor(label: string): string | undefined {
  const folded = foldCase(label);
  return ACTIVITIES.find(
    (activity) => foldCase(activity.value) === folded || foldCase(activity.label) === folded,
  )?.value;
}

export function activityLabel(activity: string): string {
  return ACTIVITIES.find((option) => option.value === activity)?.label ?? activity;
}
