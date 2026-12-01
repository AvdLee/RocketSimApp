// Where a booker schedules their RocketSim onboarding call. The same link is
// used in the Kit emails sent after an onboarding request.
export const onboardingCalendlyUrl =
  "https://calendly.com/swiftlee/rocketsim-onboarding";

// Kit form that receives every onboarding request. Subscribing to it triggers
// the Kit automation that emails the Calendly link. The form has its
// confirmation email turned off, so subscribers are auto-confirmed.
export const onboardingKitFormUrl =
  "https://app.kit.com/forms/10268250/subscriptions";
