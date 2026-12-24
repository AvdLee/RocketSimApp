---
title: "iOS Simulator Touch Indicators"
description: "Show touches in the iOS Simulator with RocketSim touch indicators. Record taps, pinch, and rotate gestures in screenshots and demo videos."
sidebar:
  label: "Touch Indicators"
  order: 5
---

RocketSim draws touch indicators on iOS Simulator screenshots and recordings when you enable them from the **Captures** side window tab or **Settings → Captures**, with optional stroke styling, color, pointer size, and touch attention mode that follows your mouse. Recorded pinch and rotate gestures show both touch points in the exported video.

Touch indicators make your recordings more engaging by showing exactly where you're interacting with the app. This is especially useful for demo videos and presentations where viewers need to follow your actions.

## Enabling touch indicators

You can configure touch indicators in the **Captures** tab of the side window or in **Settings → Captures**. Enable **Show touches in recordings** (a circle appears on each tap), **Show stroke around touches** (adds a border around touch circles), and set **Touches color** to any plain color. The same options are used for both screenshots and recordings.

![RocketSim Side Window Captures tab with touch options](./recordings/rocketsim_side_window_screenshot.png)

### Adjust the touch pointer size

Use **Touch pointer size** under **RocketSim → Settings → Captures** to make every touch indicator smaller or larger. A smaller pointer keeps compact controls visible, while a larger pointer makes taps easier to follow in demos and presentations.

The size applies to regular touch indicators, Touch Attention Mode, and recorded multi-touch gestures.

## Touch attention mode

This is the standout feature. When enabled, a constant touch indicator follows your mouse pointer throughout the entire recording. Apple uses this same technique in their demo videos — it helps viewers keep track of where the action is happening.

Touch indicators work in both GIF and MP4 recordings, including recordings of landscape and iPhone Duo Simulators. For the full set of capture options (bezels, ratio, background, and more), see [Creating Recordings](/docs/features/capturing/recordings/).

## Pinch and rotate gestures

RocketSim 15.1 also shows both touch points when you record Simulator pinch and rotate gestures. Hold `Option` to simulate the second finger, then hold `Shift` as well when you want to move the gesture center before pinching.

That means your exported videos no longer just show a single interaction point for zoom gestures, making demos of maps, charts, and media viewers much easier to follow.
