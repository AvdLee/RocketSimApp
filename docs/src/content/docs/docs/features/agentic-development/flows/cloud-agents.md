---
title: "Flows on Cloud Agents and CI"
description: "Run your team's RocketSim Flows with coding agents on cloud Macs, CI runners, or a self-hosted Mac, without the RocketSim app."
sidebar:
  label: "Flows on Cloud Agents"
  badge:
    text: Beta
    variant: caution
---

RocketSim Flows can run on a Mac without the RocketSim app, so coding agents on cloud macOS machines, CI runners, or a self-hosted Mac can run your team's [flows](/docs/features/agentic-development/flows/). You bring your own Mac: RocketSim does not sell or host cloud agents.

Flows on cloud agents is in **Beta**, with early access for teams. [Contact support](mailto:support@rocketsim.app) to turn it on.

## Requirements

- A Mac with Apple silicon running macOS 26
- Xcode and an iOS Simulator runtime

Linux cannot run the iOS Simulator.

## Set up Flows on cloud agents

### 1. Create a runner key

In [your team dashboard](https://teams.rocketsim.app/login), open **RocketSim → Flows**, turn on **Flows on cloud agents**, and create a runner key. Store it as a secret environment variable named `ROCKETSIM_RUNNER_KEY`.

### 2. Set up the Mac

```bash
brew install avdlee/rocketsim/rocketsim
rocketsim setup
```

`rocketsim setup` installs the [Agent Skill](/docs/features/agentic-development/agent-skill/), checks the Mac, and prepares a Simulator.

### 3. Ask your agent for a flow

```text
Create a RocketSim flow of what you just built.
```

To get a flow every time, add this to your project's `AGENTS.md`:

```markdown
After building a feature, create a RocketSim flow for it.
```

## More commands

| Command                                                        | Use it to                       |
| -------------------------------------------------------------- | ------------------------------- |
| `rocketsim flow sync --dir .rocketsim/flows --app <bundle-id>` | Load the flow files in a folder |
| `rocketsim flow verify --app <bundle-id>`                      | Replay flows and catch drift    |
| `rocketsim doctor`                                             | Check the setup                 |
| `rocketsim skill install`                                      | Install the Agent Skill         |

## What gets uploaded

When **Flows on cloud agents** is on, each flow's last result, failing step, and screenshots are uploaded for your team.

Screenshots can show real app data, so use test data. Uploads expire after 30 days, with up to 100 per team.

## Troubleshooting

| Error                                  | Fix                                                                                   |
| -------------------------------------- | ------------------------------------------------------------------------------------- |
| `The runner key is unknown or revoked` | Create a new key and update the `ROCKETSIM_RUNNER_KEY` secret.                        |
| `cloud_disabled`                       | Turn on **Flows on cloud agents** in the dashboard.                                   |
| `license_inactive`                     | Your team has no active RocketSim team license. A team manager can check **Billing**. |
| `not_enabled`                          | Early access is off for your team. [Contact support](mailto:support@rocketsim.app).   |
| `upgrade_required`                     | Run `brew upgrade avdlee/rocketsim/rocketsim`.                                        |
| No booted Simulator                    | Boot one. The Mac also needs an iOS Simulator runtime.                                |
| App not found                          | Install the app on the booted Simulator and check the bundle ID you pass to `--app`.  |
