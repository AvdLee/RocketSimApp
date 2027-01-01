---
title: "Taking Screenshots"
description: "Capture professional iOS Simulator and physical-device screenshots with device bezels, custom backgrounds, and App Store Connect optimization."
sidebar:
  order: 1
---

RocketSim lets you create screenshots from the **Captures** tab in the side window, with bezels, custom backgrounds (including transparent), and optional [App Store Connect optimization](/docs/features/capturing/app-store-connect-optimization/). When optimized, you can drag screenshots directly into App Store Connect.

If you want to refine the final output after capture, RocketSim includes a built-in [Post Editor](/docs/features/capturing/post-editor/) for screenshots and recordings.

RocketSim 16 also supports screenshots from connected physical iOS devices. See [Physical Device Testing](/docs/features/physical-devices/) for setup and device-specific behavior.

## Creating a screenshot

1. Open the Simulator or connect a supported physical iOS device
2. Select the **Captures** tab inside the RocketSim Side Window
3. Click **JPEG Screenshot** (when App Preview Optimized is enabled) or **PNG Screenshot**

![RocketSim Side Window Captures tab with screenshot options](./recordings/rocketsim_side_window_screenshot.png)

4. Drag or copy your screenshot from the [floating thumbnail](/docs/features/capturing/floating-thumbnail/) in the bottom right corner:

![Floating thumbnail with screenshot](./screenshots/cleanshot_2023-11-01_at_13.49.412x.png)

You can set the background, bezels, and other capture options before taking a screenshot in the **Captures** tab or in **Settings → Captures**. For the full list of options, see [Creating Recordings](/docs/features/capturing/recordings/) — the same options apply to screenshots.

Real device bezels are available for supported iPhone and iPad models, including iPhone 18 Pro, iPhone 18 Pro Max, the iPad (A16), 11-inch and 13-inch iPad Pro (M5), and the folded and unfolded iPhone Duo.

## Screenshots of iPhone Duo

RocketSim 16.6 supports capturing the iPhone Duo Simulator. A styled screenshot captures both displays and the live hinge angle, then renders the fold pose through Apple's 3D folding model. The result follows the Simulator's orientation with upright interface content, supports transparent or custom backgrounds, and uses an automatic ratio that stays compact while the Duo is folded and expands as it unfolds.

A plain screenshot (without a styled bezel) captures only the display that shows the interface: the outer display while the Duo is closed and the inner display while it is open, in that display's orientation.

New Duo screenshots open in the Post Editor straight on, with a live 3D preview, pose presets such as Angled, Book, Laptop, Desk, and Tent, and the **Star White** and **Night Sky** finishes. Read [Editing iPhone Duo captures](/docs/features/capturing/post-editor/#editing-iphone-duo-captures) for every control.

You can also capture Duo screenshots from the command line. See [iPhone Duo commands](/docs/features/agentic-development/rocketsim-cli/#iphone-duo) for `rocketsim duo pose`, `rocketsim duo hinge`, and the Duo-only `--bezel device3d` option.

## Editing a screenshot after capture

After taking a screenshot, you can open it in the [Post Editor](/docs/features/capturing/post-editor/) to adjust the final framing, background, ratio, metadata, and export styling without taking the screenshot again.

This is especially useful when you want to produce several polished variants from a single base capture.

## App Preview Optimized

:::tip
Your App Store Connect screenshots must conform to [Apple’s Screenshot Specifications](https://developer.apple.com/help/app-store-connect/reference/screenshot-specifications/). It can be challenging to convert your screenshots into the right format, but RocketSim does this all automatically for you. For the exact pixel sizes per device, see [App Store Screenshot Sizes for iOS Simulator](/blog/app-store-screenshot-sizes/).
:::

Updating your app’s screenshots can be time-consuming, but RocketSim simplifies this process by converting each capture into the right specifications.

![App Preview Optimized setting in Settings → Captures](./app_store_connect_optimized.png)

Simply enable App Preview Optimized, create your screenshot, and drag it directly into App Store Connect.

## Troubleshooting

### Why is JPEG the default?

It’s not! You probably just enabled App Preview Optimized. App Store Connect does not accept alpha channels in images, which is why we decided to go for JPEG.

### How is App Preview Optimized, optimized?

We’re converting your images to match the image specifications and resolutions as required by App Store Connect.

### How is this better than doing CMD-S on a simulator?

The Simulator has a few flaws in their screenshots:

- Landscape is not always well supported
- You’ll always get an image without device bezels
- The resolution output is not accepted by App Store Connect

Other than that, you’ll see similar results with RocketSim.

### Can I create transparent screenshots?

Yes, you can! Set the background to transparent in the **Captures** tab or in **Settings → Captures**:

![Transparent background setting in Captures](./recordings/transparent_background_setting.png)

Note that App Store Connect images can’t have alpha layers, so you need to disable **App Preview Optimized mode.** Lastly, apps like Preview make it look like your screenshot’s background isn’t transparent. It’s best to copy your image into an app like Keynote to verify transparency:

![Transparent screenshot verified in Keynote showing no background](./screenshots/cleanshot_2023-11-01_at_13.45.082x.png)
