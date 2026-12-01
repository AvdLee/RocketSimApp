import { test } from "node:test";
import assert from "node:assert/strict";

import {
  failureType,
  isTrialResponse,
  redirectOutcome,
  teamSizeBucket,
} from "../src/lib/teamsTrial.ts";

test("accepts redirect and error responses only in the documented shapes", () => {
  assert.ok(isTrialResponse({ redirectUrl: "https://example.com" }));
  assert.ok(
    isTrialResponse({ error: { type: "email", message: "Email is invalid" } }),
  );
  assert.equal(isTrialResponse({ redirectUrl: 5 }), false);
  assert.equal(isTrialResponse({ error: { type: "email" } }), false);
  assert.equal(isTrialResponse(null), false);
  assert.equal(isTrialResponse({}), false);
});

test("buckets team sizes at the documented boundaries", () => {
  assert.equal(teamSizeBucket(1), "1-5");
  assert.equal(teamSizeBucket(5), "1-5");
  assert.equal(teamSizeBucket(6), "6-10");
  assert.equal(teamSizeBucket(25), "11-25");
  assert.equal(teamSizeBucket(50), "26-50");
  assert.equal(teamSizeBucket(51), "51+");
});

test("classifies failures by error type before falling back to the status", () => {
  assert.equal(failureType(400, "business_email"), "business_email");
  assert.equal(failureType(400, "full_name"), "validation");
  assert.equal(failureType(403, "composite"), "origin");
  assert.equal(failureType(502, "composite"), "upstream");
  assert.equal(failureType(418, "composite"), "unknown");
});

test("tells a new trial from an existing license in the redirect", () => {
  assert.equal(
    redirectOutcome("https://www.rocketsim.app/signup/trial/thank-you/"),
    "created",
  );
  assert.equal(
    redirectOutcome(
      "https://teams.rocketsim.app/login?error=license_already_exists",
    ),
    "existing_license",
  );
  assert.equal(redirectOutcome("https://example.com/somewhere"), "other");
  assert.equal(redirectOutcome("not a url"), "other");
});
