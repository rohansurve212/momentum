import type { Goal } from "../api/onboarding";

export interface Option<T> {
  value: T;
  label: string;
}

export const ACTIVITIES: Option<string>[] = [
  { value: "walking", label: "Walking" },
  { value: "cycling", label: "Cycling" },
  { value: "yoga", label: "Yoga" },
  { value: "bodyweight", label: "Bodyweight exercises" },
  { value: "swimming", label: "Swimming" },
  { value: "dancing", label: "Dancing" },
  { value: "gardening", label: "Gardening" },
  { value: "stretching", label: "Stretching" },
];
export const MAX_ACTIVITIES = 8;

export const GOALS: Option<Goal | null>[] = [
  { value: null, label: "No preference" },
  { value: "routine", label: "Build a routine I can keep" },
  { value: "energy", label: "Have more energy" },
  { value: "active_ageing", label: "Stay active as I get older" },
  { value: "keep_up_family", label: "Keep up with family" },
  { value: "less_stress", label: "Feel less stressed" },
];

// The position is the wire value: 0 = Monday.
export const WEEKDAYS: Option<number>[] = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
].map((label, value) => ({ value, label }));

export const REALISTIC_MINUTES: Option<number>[] = [10, 15, 20, 30, 45].map((value) => ({
  value,
  label: `${value} minutes`,
}));
