import { apiRequest } from "./client";

export interface Me {
  id: string;
  email: string;
  display_name: string | null;
  onboarding_step: string;
  is_paused: boolean;
}

export function getMe(): Promise<Me> {
  return apiRequest<Me>("/api/me");
}

export function logout(): Promise<void> {
  return apiRequest<void>("/api/auth/logout", { method: "POST" });
}
