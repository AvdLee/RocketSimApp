// Shared client-side helpers for forms that start a Teams trial through the
// LicenseKit /api/signup/trial endpoint (the /for-teams hero form and the
// /book-onboarding form).

declare global {
  interface Window {
    plausible?: (
      eventName: string,
      options?: { props?: Record<string, string> },
    ) => void;
  }
}

type TrialErrorType =
  | "email"
  | "business_email"
  | "full_name"
  | "trial_team_size"
  | "composite";

type TrialError = {
  type: TrialErrorType;
  message: string;
};

// Response contract of the LicenseKit /api/signup/trial endpoint. Keep in
// sync with TrialApiResponse in LicenseKit's api.signup.trial route.
type TrialResponse = { error: TrialError } | { redirectUrl: string };

export const isTrialResponse = (payload: unknown): payload is TrialResponse => {
  if (typeof payload !== "object" || payload === null) return false;
  if ("redirectUrl" in payload) {
    return typeof payload.redirectUrl === "string";
  }
  if ("error" in payload) {
    const error = payload.error;
    return (
      typeof error === "object" &&
      error !== null &&
      "type" in error &&
      typeof error.type === "string" &&
      "message" in error &&
      typeof error.message === "string"
    );
  }
  return false;
};

export const teamSizeBucket = (teamSize: number): string => {
  if (teamSize <= 5) return "1-5";
  if (teamSize <= 10) return "6-10";
  if (teamSize <= 25) return "11-25";
  if (teamSize <= 50) return "26-50";
  return "51+";
};

export const failureType = (status: number, type: string): string => {
  if (type === "business_email" || type === "upstream" || type === "origin") {
    return type;
  }
  if (type === "email" || type === "full_name" || type === "trial_team_size") {
    return "validation";
  }
  if (status === 403) return "origin";
  if (status >= 500) return "upstream";
  return "unknown";
};

export const redirectOutcome = (
  redirectUrl: string,
): "created" | "existing_license" | "other" => {
  let parsed: URL;
  try {
    parsed = new URL(redirectUrl);
  } catch {
    return "other";
  }
  if (parsed.pathname.includes("/signup/trial/thank-you")) return "created";
  if (
    parsed.pathname.includes("/login") ||
    parsed.searchParams.get("error") === "license_already_exists"
  ) {
    return "existing_license";
  }
  return "other";
};
