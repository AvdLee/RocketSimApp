---
title: "Performance Trace"
description: "Record a performance trace of your app from RocketSim's side window. RocketSim starts and stops the recording and hands it to RocketTrace, which analyzes the Instruments data."
sidebar:
  order: 1
faq:
  - question: "How do I record an Instruments trace of my iOS app without opening Instruments?"
    answer: "Open RocketSim's Performance Trace tab in the Simulator side window, choose a Release build, and click Start Performance Trace. RocketSim records through RocketTrace, which runs Instruments for you. Click Stop when you have reproduced the problem and RocketTrace analyzes the recording."
  - question: "Does the Performance Trace tab work on a physical device?"
    answer: "Yes. RocketSim lists eligible builds for Simulators and for connected physical devices. RocketTrace documents the requirements for each target, including Developer Mode on the device and Xcode 27 or newer for Simulator recordings."
  - question: "Why does the Performance Trace tab not show my Debug build?"
    answer: "Debug builds are unoptimized, so their timings mislead. RocketSim lists only Release and other optimized builds. In Xcode, choose Product → Profile (⌘I) to create one."
  - question: "Do I need RocketTrace to use the Performance Trace tab?"
    answer: "Yes. RocketTrace is a separate Mac app that profiles your app with Instruments and analyzes the result. RocketSim only starts and stops the recording and shows its progress. Recording requires a RocketTrace trial or Pro access."
---

RocketSim's Performance Trace tab lets you record a performance trace of your app from the Simulator side window, without switching to Instruments. RocketSim starts and stops the recording, and [RocketTrace](https://rockettrace.app/?utm_source=rocketsim&utm_medium=referral&utm_campaign=rockettrace&utm_content=performance_trace_docs) runs Instruments and analyzes the result. This is available since RocketSim 16.4.5.

![RocketSim side window with the Performance Trace tab recording Video Compressor, showing a running timer and a Stop button](./performance-trace/performance-trace-tab.png)

## How do I record a performance trace from RocketSim?

1. Build your app as a Release or other optimized build. In Xcode, choose **Product → Profile** (`⌘I`) so the build ends up in DerivedData.
2. Open RocketSim's side window and select the **Performance Trace** tab.
3. Select the app and build you want to record.
4. Click **Start Performance Trace**. RocketSim shows each step as RocketTrace prepares the recording, such as checking the build and Xcode, booting the Simulator, and installing the app.
5. Reproduce the slow interaction in your app. A timer shows how long the recording runs.
6. Click **Stop**. RocketSim hands the recording to RocketTrace, which processes it and shows the analysis.

Keep the recording focused on one interaction you can repeat. That makes it easier to compare results after you fix something.

You can cancel while RocketTrace is preparing. Cancelling needs the latest RocketTrace.

## What do I need before the tab works?

The tab guides you through setup, so you do not have to check everything up front. It shows what is missing and a button for the next step:

- **RocketTrace installed.** RocketTrace is a separate Mac app, and the tab links you to it when it is missing.
- **RocketTrace open.** RocketSim connects to the running app. If RocketTrace is installed but closed, the tab offers to open it.
- **RocketTrace 1.5.0 or later.** Older versions cannot record from RocketSim, and the tab asks you to update.
- **The Recorder Companion.** This small helper lets RocketTrace start recordings. The tab tells you whether to install or update it.
- **A RocketTrace trial or Pro access.** Without it, the tab asks you to open RocketTrace.

RocketTrace documents the details for each target, including [how to record a performance trace](https://rockettrace.app/docs/recording/direct-recording/?utm_source=rocketsim&utm_medium=referral&utm_campaign=rockettrace&utm_content=performance_trace_docs). Recording on a Simulator needs Xcode 27 or newer, and recording on a physical device needs Developer Mode and a build signed for that device.

## Why does the tab not list my build?

The tab only lists builds that give reliable measurements:

- **Release and other optimized builds from Xcode.** Debug builds are hidden because they are unoptimized and their timings mislead. This includes builds that are not installed on the Simulator yet.
- **Builds that still exist on your Mac.** RocketTrace matches a build with its dSYM, which needs the Xcode product on disk.

If nothing is listed, the tab explains how to create a build with **Product → Profile**.

## What if RocketTrace cannot read my symbols?

When the dSYM for the selected build is missing or does not match, the tab tells you what to fix and offers **Learn More** and **Start Again**. Set **Debug Information Format** to **DWARF with dSYM File** for your Release build, rebuild, select the new build, and start again. RocketTrace explains the cause in [app symbols](https://rockettrace.app/docs/recording/app-symbols/?utm_source=rocketsim&utm_medium=referral&utm_campaign=rockettrace&utm_content=performance_trace_docs).

## What does RocketTrace find?

RocketTrace analyzes the Instruments recording and ranks problems by measured time, so you can fix the most expensive one first. It covers:

- Hangs and dropped frames
- SwiftUI views that update too often
- Swift Concurrency performance, such as actor backlogs and the main actor waiting on other work
- CPU hotspots and app-authored signposts

From a result, you can hand the findings to your AI coding agent. See [Agentic Development with RocketSim](/docs/features/agentic-development/#profile-performance-with-rockettrace) for how that fits with the rest of the agent workflow.

## Troubleshooting

If the tab keeps showing a connection problem, attach a RocketSim diagnostics report when you contact support. The report includes a RocketTrace chapter with the installed copies, whether RocketTrace is running, and recent connection history.

## Learn more

- [RocketTrace documentation](https://rockettrace.app/docs/?utm_source=rocketsim&utm_medium=referral&utm_campaign=rockettrace&utm_content=performance_trace_docs) — recording, results, and workflows
- [Build Insights](/docs/features/build-insights/build-insights/) — track how long your Xcode builds take over time
- [Agent Skill](/docs/features/agentic-development/agent-skill/) — let your agent work with the running Simulator
