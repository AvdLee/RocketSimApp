---
title: "App Store Connect Optimization"
description: "Automatically convert iOS Simulator captures to App Store Connect specifications. Create correctly sized screenshots and App Preview videos ready for upload."
sidebar:
  order: 4
---

RocketSim converts iOS Simulator screenshots and recordings to App Store Connect requirements when **App Preview Optimized** is enabled under **RocketSim Settings → Captures**, handling JPEG conversion, resolution, H.264 encoding, silent audio, and the other conversion steps described below. Turn the setting on once so each capture is ready to drag into App Store Connect without manual resizing.

App Store Connect rejects assets that don't match its exact specs: wrong resolution, wrong codec, PNG with transparency, or video without a proper audio track. Without RocketSim you end up resizing screenshots per device, converting PNG to JPEG and stripping alpha, re-encoding videos to H.264, adding silent audio so previews don't get rejected, and trimming to the right duration — all while keeping [Apple's resolution table](https://help.apple.com/app-store-connect/?lang=en/#/dev4e413fcb8) open. It's tedious and easy to get wrong.

RocketSim does it for you. Turn on **App Preview Optimized** once, and every screenshot and recording is converted to App Store Connect–ready specs. Capture, then drag into App Store Connect. No manual conversion, no rejections.

::::tip[Ship App Store assets with fewer manual steps]
App Preview Optimized handles the tedious conversion work for screenshots and recordings so your captures are ready to upload faster.
::::

## How to enable

Open **RocketSim Settings → Captures** and enable **App Preview Optimized**. From then on, every screenshot and recording is automatically converted to the correct format and resolution for the Simulator device you used.

![App Preview Optimized setting in Settings → Captures](./app_store_connect_optimized.png)

## What gets optimized

### Screenshots

Screenshots are converted from PNG to JPEG (App Store Connect doesn't accept alpha). They're resized to the exact device resolution required by App Store Connect, so you can drag them in without "invalid resolution" rejections. The [App Store screenshot sizes](/blog/app-store-screenshot-sizes/) post lists the required resolution per device.

### Recordings

Recordings are re-encoded to H.264 at no more than 30 frames per second. A silent audio track is added if missing — App Store Connect requires it for app previews. Empty frames are trimmed, and the video is resized to the correct App Store Connect preview resolution for that device.

App Store Connect also enforces other rules for app previews: **length must be between 15 and 30 seconds**, file size is capped at 500MB, and there are requirements for frame rate, audio, and file format. RocketSim 16.4.2 warns you when an App Preview Optimized recording falls outside that accepted duration, so you can adjust it before uploading. RocketSim handles format and resolution; for the full, up-to-date checklist, always check [Apple's official app preview specifications](https://help.apple.com/app-store-connect/?lang=en/#/dev4e413fcb8).

## Supported output resolutions

RocketSim maps each Simulator device to the right App Store Connect output resolution, so you don't have to look it up or resize by hand. Apple can update supported devices and resolution requirements over time, so use [Apple's official app preview specifications](https://help.apple.com/app-store-connect/?lang=en/#/dev4e413fcb8) as the source of truth for the latest supported output resolutions.

## Drag and drop to App Store Connect

Once captured, drag the [floating thumbnail](/docs/features/capturing/floating-thumbnail/) directly into App Store Connect. No export step, no manual conversion — just capture and drop.
