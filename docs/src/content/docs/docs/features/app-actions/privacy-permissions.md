---
title: "Privacy & Permissions"
description: "Grant, revoke, and reset app permissions on the iOS Simulator. Test camera, location, contacts, photos, and 15 other permission states without reinstalling."
---

RocketSim grants, revokes, and resets iOS Simulator permission states for camera, location, photos, push notifications, and the other supported types from the side window permissions picker or the status bar menu. Reset push notification permission to walk through your onboarding prompt again without reinstalling the app.

Testing permission flows is one of those things that's surprisingly tedious. You need to verify that your app handles denied permissions gracefully, that the permission dialog shows up at the right time, and that your onboarding flow works after a fresh permission state. RocketSim makes this fast.

## Supported Permissions

RocketSim supports all 15 permission types: Calendar, Camera, Contacts (Limited), Contacts, Location, Location Always, Photos (Read), Photos (Write), Push Notifications, Media Library, Microphone, Motion, Reminders, and Siri. Use **All** for bulk actions across permissions.

When testing GPS behavior, combine these permission actions with [Location Simulation](/docs/features/app-actions/location-simulation/). For example, reset Location permissions first, then simulate a saved walking route to validate your app's onboarding and permission recovery flow.

## Actions

**Grant** (available to all users) sets the permission without showing a dialog. **Revoke** (Pro) denies the permission. **Reset** (Pro) returns to the "not determined" state so the system dialog appears again on next use.

![Grant, revoke, or reset permissions](./privacy-permissions/permissions.png)

## Push Notification Reset — Unique to RocketSim

This is the standout feature. When you implement push notification support, you typically show a page explaining why notifications are needed, then the user accepts. To re-test that flow, you'd normally have to uninstall and reinstall the app.

With RocketSim, press Reset for push notifications and test again immediately. This drastically speeds up the testing cycle. It works because RocketSim directly modifies the Simulator's internal BulletinBoard configuration — something `xcrun simctl privacy` doesn't support for push notifications.

## Where to Find It

Available from both the side window (under the permissions picker) and the status bar menu.
