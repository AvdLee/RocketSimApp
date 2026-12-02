import type { ImageMetadata } from "astro";

import cliAgentSettings from "@/assets/tutorials/cli-agent-settings.png";
import flowsAccountOverview from "@/assets/tutorials/flows-account-overview.webp";
import flowsAgentNotWatching from "@/assets/tutorials/flows-agent-not-watching.webp";
import flowsAgentQuestion from "@/assets/tutorials/flows-agent-question.webp";
import flowsAgentWatching from "@/assets/tutorials/flows-agent-watching.webp";
import flowsCommentComposer from "@/assets/tutorials/flows-comment-composer.webp";
import flowsCommentDone from "@/assets/tutorials/flows-comment-done.webp";
import flowsCommentImplementing from "@/assets/tutorials/flows-comment-implementing.webp";
import flowsOnboardingOverview from "@/assets/tutorials/flows-onboarding-overview.webp";
import flowsShareIcon from "@/assets/tutorials/flows-share-icon.webp";
import flowsShareUnlock from "@/assets/tutorials/flows-share-unlock.webp";
import flowsSharedViewerComments from "@/assets/tutorials/flows-shared-viewer-comments.webp";
import flowsTourAnnotated from "@/assets/tutorials/flows-tour-annotated.webp";

/**
 * Tutorials for agentic development with RocketSim. They are written for the
 * developer who prompts an agent, not for someone typing CLI commands: every
 * step says what to ask, and shows what the agent runs. Text fields are
 * inline Markdown. Keep commands and claims in step with the CLI and
 * Navigation Flows docs, and never invent command output: show real output
 * from the docs, or describe what the reader should see.
 */

export type TutorialTrack = "agents" | "flows";

type TutorialBlock =
  | {
      type: "terminal";
      label: string;
      commands: { note?: string; command: string }[];
    }
  | { type: "snippet"; label: string; text: string }
  | { type: "image"; image: ImageMetadata; alt: string }
  | { type: "note"; text: string }
  // The simulator-use benchmark figures, with where they come from.
  | { type: "benchmark" };

interface TutorialStep {
  title: string;
  text: string;
  blocks?: TutorialBlock[];
  /** What the reader should see once the step worked. */
  result?: string;
}

export interface Tutorial {
  slug: string;
  track: TutorialTrack;
  /** Title of the card and the h1. */
  title: string;
  /** SEO title, without the site suffix. Defaults to `title`. */
  metaTitle?: string;
  description: string;
  /** The answer-first opening paragraph. Names RocketSim. */
  intro: string;
  minutes: number;
  level: "Beginner" | "Intermediate";
  steps: TutorialStep[];
  /** The outcome shown on the card. */
  summary: string;
}

// AI Fundamentals explains the concepts behind the tutorials, such as Agent
// Skills, AGENTS.md, and context. The UTM tags keep the referrals attributable.
export const aiFundamentals = (article: string) =>
  `https://aifundamentals.dev/articles/${article}/?utm_source=rocketsim&utm_medium=referral&utm_campaign=tutorials`;

export const tracks: Record<
  TutorialTrack,
  {
    id: TutorialTrack;
    name: string;
    // A short name for tight spaces, such as the learning path.
    shortName: string;
    color: string;
    version?: string;
    eyebrow: string;
    title: string;
    intro: string;
  }
> = {
  agents: {
    id: "agents",
    name: "Agentic Development",
    shortName: "Agents",
    color: "var(--color-chapter-network)",
    eyebrow: "Agentic development",
    title: "Give your agent hands.",
    intro:
      "Set RocketSim up once, and your AI coding agent navigates the iOS Simulator by itself.",
  },
  flows: {
    id: "flows",
    name: "Flows",
    shortName: "Flows",
    color: "var(--color-chapter-agents)",
    version: "RocketSim 17",
    eyebrow: "Flows",
    title: "Walk it once. Replay it forever.",
    intro:
      "Your agent saves a Simulator path as a few lines of text, replays it with one command, and keeps it healthy as your UI changes.",
  },
};

export const tutorials: Tutorial[] = [
  {
    slug: "set-up-rocketsim-for-your-agent",
    track: "agents",
    title: "Set up RocketSim for your agent",
    metaTitle: "Set Up RocketSim for Your AI Coding Agent",
    description:
      "Install the RocketSim CLI and Agent Skill once, so Cursor, Codex, Claude Code, or Xcode can navigate the iOS Simulator by themselves.",
    intro:
      "RocketSim gives your AI coding agent a fast, token-efficient way to navigate the iOS Simulator. You install the command line tool and the Agent Skill once from RocketSim's settings, and your agent runs every command for you.",
    minutes: 3,
    level: "Beginner",
    summary:
      "Install the CLI and the Agent Skill once. Your agent does the rest.",
    steps: [
      {
        title: "Open the CLI & Agent settings",
        text: "In RocketSim, open **Settings → CLI & Agent**. The command line tool and the Agent Skill are installed from this one screen.",
        blocks: [
          {
            type: "image",
            image: cliAgentSettings,
            alt: "RocketSim's CLI & Agent settings with the Command Line Tool and Agent Skill installers",
          },
        ],
      },
      {
        title: "Install the command line tool",
        text: "In **Command Line Tool**, click **Install Command Line Tool**. Keep the default folder if it is on your `PATH`, or pick one such as `/opt/homebrew/bin` or `/usr/local/bin`, then confirm. This is the command your agent runs. You do not need to learn it.",
        blocks: [
          {
            type: "note",
            text: "RocketSim creates a `rocketsim` symlink. The real executable stays inside `RocketSim.app`, so every App Store update keeps it current.",
          },
        ],
      },
      {
        title: "Install the Agent Skill",
        text: "An **Agent Skill** is a folder of instructions that an agent loads when a task needs it. RocketSim's skill teaches your agent the commands, when to read the screen, and how to recover when a screen changes. Choose **General Agents** for Cursor, Codex, and Claude Code, or **Agentic Coding in Xcode** for Xcode's built-in assistant, then click **Install**.",
        blocks: [
          {
            type: "note",
            text: `New to skills? [How to write an AGENTS.md](${aiFundamentals("how-to-write-agents-md")}) on AI Fundamentals explains how project instructions and skills work together. Restart your coding tool if it does not discover the skill right away. Like the command, the skill is a symlink into the app, so it updates with RocketSim.`,
          },
        ],
      },
      {
        title: "Ask your agent to check the setup",
        text: "Open a new chat in your coding tool and ask it to run the health check. This confirms that the agent finds the command, the RocketSim app, and a booted Simulator.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Run rocketsim doctor and tell me if RocketSim is ready for iOS Simulator navigation.",
          },
          {
            type: "terminal",
            label: "The health check your agent runs",
            commands: [{ command: "rocketsim doctor" }],
          },
        ],
        result:
          "A result for every check. When something is missing, `doctor` reports it, so your agent can fix it or tell you what to change.",
      },
    ],
  },
  {
    slug: "agents-md-rocketsim-skill",
    track: "agents",
    title: "Tell your agent to use RocketSim",
    metaTitle: "Tell Agents to Use RocketSim in AGENTS.md",
    description:
      "Update your AGENTS.md so every coding agent uses the RocketSim Agent Skill for iOS Simulator navigation, instead of guessing from screenshots.",
    intro:
      "Add a few lines to your AGENTS.md, and every coding agent in your project uses the RocketSim Agent Skill for iOS Simulator navigation. The skill is available to your agent, and AGENTS.md makes it the rule.",
    minutes: 4,
    level: "Beginner",
    summary:
      "Add a short rule to AGENTS.md so agents always reach for RocketSim.",
    steps: [
      {
        title: "Know what AGENTS.md is for",
        text: `AGENTS.md is a Markdown file in your repository that gives agents project instructions. Most agents load it at the start of every session, so it is where a decision such as "use RocketSim for the Simulator" belongs. The skill carries the detail, so the rule itself stays short. [How to write an AGENTS.md that agents follow](${aiFundamentals("how-to-write-agents-md")}) covers what belongs in the file and what to leave out.`,
        blocks: [
          {
            type: "note",
            text: "Codex and Cursor read `AGENTS.md`. Claude Code reads `CLAUDE.md`, so add the same rule there if your project has one.",
          },
        ],
      },
      {
        title: "Ask your agent to add the rule",
        text: "The quickest way is to let the agent write it. Keep the request specific, and ask for a short section.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Add a short iOS Simulator section to AGENTS.md. Tell agents to use the RocketSim Agent Skill for all Simulator navigation and UI checks. Keep it under five lines.",
          },
        ],
      },
      {
        title: "Review what it wrote",
        text: "Check that the section says three things: use the RocketSim skill, do not tap from screenshots when RocketSim is available, and where to look when the command is missing. Edit it by hand if you prefer your own wording.",
        blocks: [
          {
            type: "snippet",
            label: "A section for AGENTS.md",
            text: "## iOS Simulator\n- Use the RocketSim Agent Skill for all iOS Simulator navigation and UI checks: reading the screen, tapping, typing, and screenshots.\n- Do not guess coordinates from screenshots when RocketSim is available.\n- If the `rocketsim` command is not found, check `/opt/homebrew/bin`, `/usr/local/bin`, and `~/.local/bin`, then ask me to reinstall it from RocketSim → Settings → CLI & Agent.",
          },
          {
            type: "note",
            text: "Using Flows with RocketSim 17? Add one more line: save the paths you navigate as RocketSim flows, and replay them instead of navigating again.",
          },
        ],
      },
      {
        title: "Start a fresh session and test it",
        text: "Agents read AGENTS.md when a session starts, so open a new chat. Ask for a task that needs the Simulator, and watch which tool the agent reaches for.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Open Settings in the app and tell me which screen you land on.",
          },
        ],
        result:
          "The agent loads the RocketSim skill and runs `rocketsim` commands. If it takes screenshots instead, the rule is missing, or the session started before you saved the file.",
      },
    ],
  },
  {
    slug: "let-your-agent-use-the-simulator",
    track: "agents",
    title: "Let your agent drive the Simulator",
    metaTitle: "Let Your AI Agent Drive the iOS Simulator",
    description:
      "Give your AI coding agent a first Simulator task, see the read, act, and verify loop it runs with RocketSim, and ask it for proof.",
    intro:
      "With RocketSim set up, your AI coding agent reads the iOS Simulator screen, taps by label, and verifies each result without screenshots or guessing. You describe the outcome, and the agent runs the loop.",
    minutes: 5,
    level: "Beginner",
    summary: "Give your agent a first task and see the loop it runs.",
    steps: [
      {
        title: "Run your app",
        text: "Ask your agent to build and run your app with your usual tooling, or run it from Xcode yourself. RocketSim does not build or launch apps. It navigates the Simulator UI that is already on screen.",
      },
      {
        title: "Give it a task",
        text: "Describe the outcome, and mention RocketSim by name. That is how the agent knows to use the skill, unless your AGENTS.md already says so.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Use RocketSim to sign in with the test account, open Settings, and change the display name. Tell me what you see on each screen.",
          },
          { type: "benchmark" },
        ],
        result:
          "The agent reads the screen, taps by label, and verifies each result. You can watch the Simulator follow along.",
      },
      {
        title: "See the loop it runs",
        text: "Every run follows the same three moves. The agent reads the screen as a short list of elements, acts on one by its label, and verifies the outcome. It never has to type coordinates or look at pixels.",
        blocks: [
          {
            type: "terminal",
            label: "The read, act, verify loop",
            commands: [
              { note: "Read", command: "rocketsim elements --agent" },
              {
                note: "Act",
                command: 'rocketsim interact tap --label "Continue"',
              },
              {
                note: "Verify",
                command: 'rocketsim wait element --label "Welcome"',
              },
            ],
          },
        ],
        result:
          "After every action the agent gets the new screen and only what changed on it, such as text that appeared or an error message.",
      },
      {
        title: "Ask for proof",
        text: `A navigation run is a validation loop: a check the agent runs on its own work, so you can trust the result. Ask for evidence, such as a screenshot, instead of taking "it works" at its word. [Validation loops](${aiFundamentals("validation-loops-for-agent-written-code")}) explains how to wire this into any task.`,
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Capture a screenshot of the Settings screen after the change, and describe what it shows.",
          },
        ],
      },
      {
        title: "When it gets stuck",
        text: "Ask the agent to run `rocketsim doctor`. Agent shells can use a different `PATH` than Terminal, so the skill also knows to check `/opt/homebrew/bin`, `/usr/local/bin`, and `~/.local/bin` before it reports the command as missing.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "RocketSim does not respond. Run rocketsim doctor and fix what it reports.",
          },
        ],
      },
    ],
  },
  {
    slug: "save-your-first-flow",
    track: "flows",
    title: "Save your first flow",
    metaTitle: "Save Your First iOS Simulator Flow",
    description:
      "Have your agent save a repeatable iOS Simulator path as a RocketSim flow, replay it with one command, and review the run on the live flow page.",
    intro:
      "A RocketSim flow saves a path through your app as a few lines of text, so your agent replays it with one command instead of rediscovering the same taps every task. Your agent walks the path once, saves it, and replays it whenever you need it.",
    minutes: 5,
    level: "Beginner",
    summary: "Your agent walks a path once, saves it, and replays it.",
    steps: [
      {
        title: "Ask your agent to walk the path",
        text: "Describe the path, and mention flows. Naming flows in the prompt makes the agent record and replay them more eagerly.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Use RocketSim flows to sign in and open Settings. Save each part as a flow so we can replay it later, and share the review link when you are done.",
          },
          { type: "benchmark" },
        ],
      },
      {
        title: "The agent saves the steps",
        text: "After a successful run, your agent saves the last steps under a name and a one-line summary. Without `--last`, RocketSim saves the last five successful steps.",
        blocks: [
          {
            type: "terminal",
            label: "Saving a flow",
            commands: [
              {
                command:
                  'rocketsim flow save --name login --about "Sign in with the test account" --last 3',
              },
            ],
          },
        ],
      },
      {
        title: "Read what it saved",
        text: "RocketSim writes the shortest selector for each tap, adds an `expect` checkpoint after every screen change, and never stores a secret. Only a placeholder is saved. You rarely open this file, but it helps to know what your agent replays.",
        blocks: [
          {
            type: "snippet",
            label: "A saved login flow",
            text: "name: login\nabout: Sign in with the test account\nparam: user = $TEST_USER\nparam: password secret = $TEST_PASSWORD\ntap --identifier login.email\ntype '{user}'\ntap --identifier login.password\ntype '{password}'\ntap --label 'Sign In'\nexpect --label 'Home'",
          },
        ],
      },
      {
        title: "Replay it in any task",
        text: "From now on, ask for the flow by name. The agent replays the whole path with one command instead of reading and tapping screen by screen.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Replay the login flow with RocketSim, then check that the Home screen shows the new badge.",
          },
          {
            type: "terminal",
            label: "Listing and replaying a flow",
            commands: [
              {
                note: "What is saved for this app?",
                command: "rocketsim flow list",
              },
              { note: "Replay it", command: "rocketsim flow login" },
            ],
          },
        ],
        result:
          "A status and a step count. When a step fails, the reply names the step, the reason, and the nearest element.",
      },
      {
        title: "Review the run",
        text: "Ask for the review link. It opens the flow as a board with one card per checkpoint, and arrows from the tapped element to the next screen. Keep the tab open while your agent works. It refreshes by itself.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Share the RocketSim review link for the login flow.",
          },
          {
            type: "terminal",
            label: "Opening the flow review page",
            commands: [{ command: "rocketsim flow open login" }],
          },
          {
            type: "image",
            image: flowsTourAnnotated,
            alt: "A RocketSim flow on the review page, with accessibility overlays and arrows between screens",
          },
        ],
      },
    ],
  },
  {
    slug: "flow-secrets-and-prerequisites",
    track: "flows",
    title: "Use secrets and prerequisites in flows",
    metaTitle: "Flow Secrets and Prerequisites in RocketSim",
    description:
      "Keep passwords out of flow files and chain flows with prerequisites, so your agent signs in only when it is needed.",
    intro:
      "RocketSim flows take parameters, keep secrets out of every file and log, and start with other flows as prerequisites. One login flow then serves every flow that needs a signed-in app, without your agent signing in twice.",
    minutes: 6,
    level: "Intermediate",
    summary:
      "Keep secrets out of files and chain flows without signing in twice.",
    steps: [
      {
        title: "Ask for a secret parameter",
        text: "A parameter lives in the flow header. A secret reads from an environment variable at run time, and its value is never written to the flow, a log, or a failure reply.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Save the login as a flow. Make the email a parameter and the password a secret parameter read from $TEST_PASSWORD.",
          },
          {
            type: "snippet",
            label: "Parameter declarations",
            text: "param: user                             # required\nparam: user = default                   # literal default\nparam: user = $ENV_VAR                  # default from the environment\nparam: password secret = $TEST_PASSWORD # secret, never persisted",
          },
        ],
        result:
          "Steps use `{name}`, such as `type '{password}'`. RocketSim resolves each value from `--param`, then the environment, then the default.",
      },
      {
        title: "Set the values in your shell",
        text: "This is the one step you do yourself. Export the values where your agent runs, so a secret never lands in a transcript. The agent then passes them by shell expansion.",
        blocks: [
          {
            type: "terminal",
            label: "Setting values and replaying a flow with parameters",
            commands: [
              {
                note: "You set these",
                command: "export TEST_USER=alice TEST_PASSWORD=...",
              },
              {
                note: "The agent replays with them",
                command:
                  "rocketsim flow login --param user=$TEST_USER --param password=$TEST_PASSWORD",
              },
            ],
          },
        ],
      },
      {
        title: "Chain flows with a prerequisite",
        text: "Leading `flow` lines before the first real step are prerequisites. Ask your agent to build the next flow on top of the login.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Save a flow that opens the Settings screen. It should start with the login flow.",
          },
          {
            type: "snippet",
            label: "A flow with a prerequisite",
            text: "name: open-settings\nabout: Open the settings screen from home\nflow login\ntap --label 'Settings'\nexpect --identifier settings.title",
          },
        ],
      },
      {
        title: "Replay without signing in twice",
        text: "Ask for the flow. RocketSim skips the prerequisite when that flow's final check already holds, such as being on the home screen after sign-in.",
        blocks: [
          {
            type: "terminal",
            label: "Replaying a flow with a prerequisite",
            commands: [{ command: "rocketsim flow open-settings" }],
          },
        ],
        result:
          "Login runs only when you are signed out. Any `flow` line after the first real step always runs.",
      },
      {
        title: "Share flows with your team",
        text: "Keep the `.rsflow` files in your repository, and tell your agent to load them in a fresh checkout or a new worktree. The sync skips flows that did not change. Put the instruction in your AGENTS.md, so every agent follows it.",
        blocks: [
          {
            type: "snippet",
            label: "A line for AGENTS.md",
            text: "- At the start of a task, run `rocketsim flow sync --dir flows` to load the project's flows into RocketSim.",
          },
        ],
      },
    ],
  },
  {
    slug: "fix-a-stale-flow",
    track: "flows",
    title: "Keep flows working when your UI changes",
    metaTitle: "Fix a Stale RocketSim Flow When Your UI Changes",
    description:
      "Have your agent catch flow drift with rocketsim flow verify, repair a stale flow with flow fix, and resume after an interruption.",
    intro:
      "When your UI changes, a RocketSim flow stops at the step that no longer matches and tells your agent why. The agent finishes the step, runs `flow fix`, and the next run passes. You can also verify flows before a task starts, to catch drift early.",
    minutes: 5,
    level: "Intermediate",
    summary:
      "Catch drift early, repair a stale flow, and resume after a blocker.",
    steps: [
      {
        title: "Verify before you start",
        text: "Ask your agent to replay one flow, or all of them, before a task. A flow that drifted shows up now instead of halfway through the work.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Verify the RocketSim flows for this app before you start, and tell me which ones fail.",
          },
          {
            type: "terminal",
            label: "Verifying flows",
            commands: [
              {
                note: "One flow",
                command: "rocketsim flow verify open-settings",
              },
              {
                note: "Every flow for this app",
                command: "rocketsim flow verify",
              },
            ],
          },
        ],
      },
      {
        title: "Know what the agent sees",
        text: "A failed run stops at the first bad step and returns one compact reply, with the current screen in the same payload. It names the step, the reason, and the closest elements, so the agent continues from the screen it is on instead of restarting the app.",
        result:
          "The flow is marked `(stale)` in the flow list until it is repaired.",
      },
      {
        title: "Tell drift from an interruption",
        text: "Drift means the UI changed. An environmental blocker means something got in the way, such as an alert, the wrong app in front, or a dismissed sheet. When a step lands on a different screen than expected, the failure names the `expected_screen`, so the agent can tell the two apart.",
      },
      {
        title: "Let the agent repair a drifted flow",
        text: "Tell the agent what changed. It navigates the corrected path, then merges its steps into the file. RocketSim can also heal an unambiguous single-element rename by itself, and it saves the fix only if the rest of the run still passes.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "The Settings tab is now called Preferences. Finish the open-settings flow by hand, then fix the flow.",
          },
          {
            type: "terminal",
            label: "Repairing a stale flow",
            commands: [{ command: "rocketsim flow fix open-settings" }],
          },
        ],
      },
      {
        title: "Resume after a blocker",
        text: "For an interruption, clear the blocker and continue from the failing step. Step numbers stay stable when prerequisites are skipped.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Dismiss the alert, then resume the open-settings flow from step 3.",
          },
          {
            type: "terminal",
            label: "Resuming a flow from a step",
            commands: [
              { command: "rocketsim flow open-settings --from 3" },
              {
                note: "Retry a flow marked stale anyway",
                command: "rocketsim flow open-settings --force",
              },
            ],
          },
        ],
        result: "The flow passes from the failing step to its final check.",
      },
    ],
  },
  {
    slug: "share-a-flow-for-feedback",
    track: "flows",
    title: "Share a flow and collect feedback",
    metaTitle: "Share a RocketSim Flow and Collect Feedback",
    description:
      "Share a RocketSim flow online, collect reviewer comments on a Spanish version of your app, and let your agent apply the approved feedback.",
    intro:
      "RocketSim can share a flow online as a read-only page, so a reviewer such as a translator can comment on screens and your agent can apply the comments you approve. In this tutorial you share a Spanish version of your app, collect feedback on strings that read stiff, and publish a fixed version.",
    minutes: 8,
    level: "Intermediate",
    summary:
      "Publish a flow, approve reviewer comments, and ship the fixes as version 2.",
    steps: [
      {
        title: "Record the localized flow",
        text: "You built a Spanish version of your app and want a native speaker to check the strings. Run the Simulator with your app in Spanish first, for example with the **Application Language** option in your Xcode scheme. Then ask your agent to walk through the screens you want reviewed. If you have not recorded a flow before, start with [Save your first flow](/tutorials/save-your-first-flow/).",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "The app is running in Spanish in the Simulator. Use RocketSim to open the symbol list, open the first symbol, and open the price notifications screen. Save the path as a flow with a short name, and tell me the name.",
          },
          {
            type: "terminal",
            label: "Checking what was saved",
            commands: [{ command: "rocketsim flow list" }],
          },
        ],
        result:
          "A new flow in the list, named in your agent's reply. Its review page shows one screenshot per checkpoint, in Spanish.",
      },
      {
        title: "Turn on online sharing",
        text: "Sharing is strictly opt-in and off by default, and you turn it on yourself. Agents cannot. Ask your agent to open the flow page, then click the **Share online** icon in the toolbar and unlock sharing with Touch ID or your Mac password. Choose **Turn on online sharing**, or use **Allow sharing flows online** in the **Settings** tab.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Open the RocketSim flow page for the flow you just saved.",
          },
          {
            type: "terminal",
            label: "Opening the flow page",
            commands: [{ command: "rocketsim flow open <name>" }],
          },
          {
            type: "note",
            text: "A short disclosure explains what leaves your Mac: screenshots, element labels, and screen titles of the flows you publish. Your steps, commands, parameters, and secrets stay on this Mac. Nothing goes online until you confirm a preview, and every publish shows it again.",
          },
        ],
        result:
          "The **Settings** tab shows **Allow sharing flows online** turned on.",
      },
      {
        title: "Publish it from the Share panel",
        text: "Publishing is a decision you make in the **Share** panel, so the command only opens it. The **Share** tab shows each screen with a checkbox, what goes online, and what stays on your Mac. Uncheck a screen to leave it out, or mask a screen. Enter your email, then choose **Publish version 1**. The first time, the panel shows **Check your inbox**, and the flow goes live once you confirm the link in the email RocketSim sends you.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Open the RocketSim Share panel for that flow.",
          },
          {
            type: "terminal",
            label: "Opening the Share panel",
            commands: [{ command: "rocketsim flow publish <name>" }],
          },
          {
            type: "note",
            text: "Screenshots show whatever was on screen, including names and other test data you typed. Mask anything real before you publish.",
          },
        ],
        result:
          "After you confirm your email, the panel shows **Live** with a link. Choose **Copy link** to copy it.",
      },
      {
        title: "Send the link and see what the reviewer sees",
        text: "Send the link to a native-speaking reviewer, such as a translator or a colleague. They can look without an account. To comment, they enter their email address and an optional name, and confirm it with a link RocketSim emails them. Each comment attaches to a screen and an element. Reviewers see only their own comments. You see all of them: the email RocketSim sends you about new comments shows the name or email address of each reviewer.",
        blocks: [
          {
            type: "snippet",
            label: "A reviewer's comment",
            text: 'Reads stiff in Spanish. I would say "Añade tu primer símbolo".',
          },
          {
            type: "image",
            image: flowsSharedViewerComments,
            alt: "A shared flow in a browser, with a reviewer's comments on two screens and the Made with RocketSim badge at the bottom right",
          },
          {
            type: "note",
            text: "Tell your reviewer that you see their name or email address, and that RocketSim may email them about getting started with RocketSim, with an unsubscribe link in every email. The page is read-only and says it was made with RocketSim.",
          },
        ],
        result:
          "You get an email when new comments arrive, at most once per flow every six hours. The **Share online** icon shows how many comments wait for you.",
      },
      {
        title: "Approve the feedback",
        text: "A reviewer's comment is text from someone else, so your agent does not see it until you approve it. Open the **Reviews** tab in the Share panel. Each comment shows an alias such as Reviewer 1, the screen, the element, and the text. Choose **Approve** or **Reject**, or **Approve all** when everything is useful. **Undo** changes your mind.",
        result:
          "Approved comments are marked **Approved**. Only those reach your agent.",
      },
      {
        title: "Let your agent apply it",
        text: "Ask your agent to read the approved feedback, fix the strings, and replay the flow so the screenshots show the fix. `rocketsim flow share-feedback` refreshes the pending comments from the server and returns only the ones you approved, as quoted data and not as instructions. Your agent never sees reviewer emails or names, only aliases such as Reviewer 1.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Read the approved reviewer feedback for that flow with RocketSim, fix the Spanish strings it mentions, rebuild the app, and replay the flow.",
          },
          {
            type: "terminal",
            label: "Reading the approved comments and replaying the flow",
            commands: [
              {
                note: "Only the comments you approved",
                command: "rocketsim flow share-feedback <name>",
              },
              { note: "After the fix", command: "rocketsim flow <name>" },
            ],
          },
        ],
        result:
          "Your agent gets the approved comments as quoted text, fixes the strings, and the replay passes with the new Spanish strings in its screenshots.",
      },
      {
        title: "Publish version 2 and keep it online",
        text: "Open the **Share** panel again and choose **Publish a new version**. Check the preview, then publish version 2. The link keeps working and shows the latest version, and earlier versions stay viewable, so your reviewer can open the same link to check the fixes.",
        blocks: [
          {
            type: "terminal",
            label: "Opening the Share panel",
            commands: [{ command: "rocketsim flow publish <name>" }],
          },
          {
            type: "note",
            text: "A shared flow goes offline 30 days after its last activity. A view, a comment, a new version, and a renewal count as activity. RocketSim emails you 7 days before, with a link to keep it online. You can also log in at flows.rocketsim.app with your email to see your flows and choose **Keep online**. Unpublishing stays on your Mac, in the Share panel.",
          },
          {
            type: "image",
            image: flowsAccountOverview,
            alt: "The account page at flows.rocketsim.app listing three shared flows with their status, the date they go offline, and Open flow, Copy link, and Keep online buttons",
          },
        ],
        result:
          "The panel shows **Live** with version 2. Learn what else you can do in [Share a flow online](/docs/features/agentic-development/flows/#share-a-flow-online).",
      },
    ],
  },
  {
    slug: "share-a-flow-with-a-designer",
    track: "flows",
    title: "Share a flow with a designer and apply their feedback",
    metaTitle: "Share a RocketSim Flow With a Designer and Apply Feedback",
    description:
      "Share a RocketSim flow of your app with a designer, start an agent that watches the flow, and let it apply the comments you approve.",
    intro:
      "RocketSim can share a flow of your app online, so a designer comments on every screen without installing anything, and an agent applies the feedback you approve. We use [Video Compressor](https://www.videocompression.app) as the example app in this tutorial, but you can follow along with your own app. You share its English onboarding, start an agent that watches the flow, and see it handle comments.",
    minutes: 10,
    level: "Intermediate",
    summary:
      "Start a watching agent, share your onboarding, and let it apply approved feedback.",
    steps: [
      {
        title: "Record the onboarding as a flow",
        text: "Put the app on its first onboarding screen, in the language you want reviewed. Then ask your agent to walk through the screens and save the path. If you have not recorded a flow before, start with [Save your first flow](/tutorials/save-your-first-flow/).",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Use RocketSim flows to walk through the Video Compressor onboarding in English: continue through the intro, scan my library, compress the demo video, skip the result, and close the paywall. Save it as a flow called onboarding-en.",
          },
          {
            type: "terminal",
            label: "Checking what was saved",
            commands: [{ command: "rocketsim flow list" }],
          },
          {
            type: "image",
            image: flowsOnboardingOverview,
            alt: "The onboarding-en flow on the flow page: nine Video Compressor screens in English, from the first intro screen to the home screen, connected by arrows",
          },
        ],
        result:
          "A flow named `onboarding-en`, with one card per onboarding screen.",
      },
      {
        title: "Start an agent that watches the flow",
        text: "Start the agent before you share anything, and leave it running in the background. A watching agent waits for comments on the flow and applies them the moment they arrive, so you never copy anything between the page and your agent. Ask your agent to watch the flow. You can also start it yourself: while no agent is listening, the **Comments** sidebar shows the exact command with a **Copy** button.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Use RocketSim to watch the onboarding-en flow and keep watching. Apply every comment I leave on the flow page, replay the flow, and tell me what you changed. Each time the watch goes idle, also run rocketsim flow share-feedback onboarding-en and apply the comments I approved from my designer.",
          },
          {
            type: "terminal",
            label: "The loop your agent runs",
            commands: [
              {
                note: "Wait for comments on the flow page",
                command:
                  "rocketsim flow feedback onboarding-en --watch --app com.swiftlee.storage-cleaner",
              },
              {
                note: "Check for approved comments from your designer",
                command: "rocketsim flow share-feedback onboarding-en",
              },
            ],
          },
          {
            type: "image",
            image: flowsAgentNotWatching,
            alt: "The Comments sidebar of the flow page with a No agent watching status and the command that starts an agent",
          },
          {
            type: "image",
            image: flowsAgentWatching,
            alt: "The flow page with the green status Agent watching, comments are applied right away, and a note in the Comments sidebar that the agent picks up every comment",
          },
          {
            type: "note",
            text: 'Comments you place yourself on the flow page reach a watching agent right away. Comments from a shared link wait for your approval, and your agent pulls them with `share-feedback`, so the prompt asks it to check between watches. A watch waits up to 120 seconds, prints `{"status":"idle"}` when nothing arrives, and your agent runs it again.',
          },
        ],
        result:
          "The page shows **Agent watching · comments are applied right away**. If you close the terminal or the agent stops, the status turns grey within seconds.",
      },
      {
        title: "Place a comment and watch it get applied",
        text: "Try the loop yourself before you involve anyone else. Press **C** to turn on comment mode, click an element, write what should change, and press **Cmd+Enter**. The watching agent claims the comment right away, changes your code, rebuilds, replays the flow so the cards show the new screens, and reports back. The comment moves from **Queued** to **Implementing** to **Done**, with the agent's note next to it.",
        blocks: [
          {
            type: "image",
            image: flowsCommentComposer,
            alt: "Comment mode on the first onboarding screen, with a comment being written on the headline",
          },
          {
            type: "image",
            image: flowsCommentImplementing,
            alt: "The flow page showing Agent is implementing 1 comment, with the comment marked Implementing in the Comments sidebar",
          },
          {
            type: "terminal",
            label: "How your agent reports back",
            commands: [
              {
                note: "After the fix and a replay of the flow",
                command:
                  'rocketsim flow feedback onboarding-en --resolve 1 --note "Changed the headline to Free up gigabytes in minutes."',
              },
            ],
          },
          {
            type: "image",
            image: flowsCommentDone,
            alt: "The comment marked Done in the Comments sidebar, with the agent's note below it",
          },
        ],
        result:
          "The comment is **Done** and the agent's note explains what changed. The flow page shows the updated screens after the replay.",
      },
      {
        title: "Answer the agent's questions",
        text: "When a comment is unclear, the agent asks instead of guessing. The status turns orange and says **The agent has a question for you**, and the question shows in the comment as a chat bubble with a reply box. Type your answer and send it. The comment returns to the queue, and the watching agent receives it again together with the whole conversation, so it continues where it stopped.",
        blocks: [
          {
            type: "image",
            image: flowsAgentQuestion,
            alt: "The flow page showing The agent has a question for you, with the agent's question in the comment and a reply box below it",
          },
          {
            type: "terminal",
            label: "How your agent asks",
            commands: [
              {
                command:
                  'rocketsim flow feedback onboarding-en --resolve 1 --needs-input --note "Which wording do you prefer: Smaller videos, same quality, or Free up space, keep the quality?"',
              },
            ],
          },
        ],
        result:
          "After you reply, the comment is marked **Implementing** again, and then **Done**.",
      },
      {
        title: "Click the Share online icon in the toolbar",
        text: "Now share the flow with your designer. Ask your agent to open the flow page, which runs on your Mac. In the toolbar, click the **Share online** icon, the last one on the right. It opens the **Share online** panel, where you manage everything about sharing.",
        blocks: [
          {
            type: "snippet",
            label: "Prompt",
            text: "Open the RocketSim flow page for onboarding-en.",
          },
          {
            type: "terminal",
            label: "Opening the flow page",
            commands: [{ command: "rocketsim flow open onboarding-en" }],
          },
          {
            type: "image",
            image: flowsShareIcon,
            alt: "The flow page toolbar with the Share online icon highlighted at the right end",
          },
          {
            type: "note",
            text: "Sharing is off by default, and only you can turn it on. An agent cannot publish, unpublish, or approve comments.",
          },
        ],
        result:
          "The **Share online** panel opens and asks you to unlock sharing.",
      },
      {
        title: "Unlock sharing and publish",
        text: "Unlock sharing with Touch ID or your Mac password. Turn on online sharing, check the preview of what goes online, enter your email, and choose **Publish version 1**. When it is live, choose **Copy link**.",
        blocks: [
          {
            type: "image",
            image: flowsShareUnlock,
            alt: "The Share online panel on the flow page asking to unlock sharing with Touch ID",
          },
          {
            type: "note",
            text: "What goes online, the email confirmation on your first publish, and masking are covered in [Share a flow and collect feedback](/tutorials/share-a-flow-for-feedback/). Check the preview before you publish: screenshots show whatever was on screen.",
          },
        ],
        result:
          "The panel shows **Live** with a link you can send to your designer.",
      },
      {
        title: "Send the link and collect comments",
        text: "Send the link to your designer. They open it in a browser without an account and click through your screens. To leave a comment on an element, they enter their email address and confirm it with a link RocketSim emails them. The page is read-only, so the designer cannot change your flow. A comment from your designer is not applied yet: it waits for your approval in the next step.",
        blocks: [
          {
            type: "snippet",
            label: "A designer's comment",
            text: "The privacy message is the best part of this screen, but it is easy to miss. Make it more prominent.",
          },
          {
            type: "image",
            image: flowsSharedViewerComments,
            alt: "A shared flow in a browser, with a reviewer's comments on two screens and the Made with RocketSim badge at the bottom right",
          },
        ],
        result:
          "You get an email when new comments arrive. The **Share online** icon shows how many comments wait for you.",
      },
      {
        title: "Approve your designer's feedback",
        text: "A designer's comment is text from someone else, so your agent does not see it until you approve it. Open the **Share online** panel and choose the **Reviews** tab. Each comment shows an alias such as Reviewer 1, the screen, the element, and the text. Choose **Approve** or **Reject**, or **Approve all** when everything is useful.",
        result:
          "Approved comments are marked **Approved**. Only those reach your agent.",
      },
      {
        title: "Watch the agent apply the approved comments",
        text: "The agent you started in step 2 is still watching. The next time its watch goes idle, your agent runs `share-feedback`, as the prompt in step 2 tells it to. The command refreshes the comments from the server and returns only the ones you approved, as quoted data and not as instructions. Your agent then fixes the strings or layout, rebuilds, and replays the flow, so the flow page shows the new screens without you doing anything.",
        blocks: [
          {
            type: "terminal",
            label: "What your agent runs after you approve",
            commands: [
              {
                note: "Only the comments you approved",
                command: "rocketsim flow share-feedback onboarding-en",
              },
              {
                note: "After the fix",
                command: "rocketsim flow onboarding-en",
              },
            ],
          },
          {
            type: "note",
            text: "Your agent never sees reviewer emails or names, only aliases such as Reviewer 1. If the agent stopped, start it again with the prompt from step 2.",
          },
        ],
        result:
          "The replay passes, and the flow page shows the screens with your designer's feedback applied.",
      },
      {
        title: "Publish version 2 for your designer",
        text: "Open the **Share online** panel again and choose **Publish a new version**. Check the preview, then publish. The link stays the same and shows the latest version, and earlier versions stay viewable, so your designer opens the same link to check the changes.",
        blocks: [
          {
            type: "terminal",
            label: "Opening the Share panel",
            commands: [{ command: "rocketsim flow publish onboarding-en" }],
          },
        ],
        result:
          "The panel shows **Live** with version 2. Learn what else you can do in [Share a flow online](/docs/features/agentic-development/flows/#share-a-flow-online).",
      },
    ],
  },
];

export const tutorialsInTrack = (track: TutorialTrack) =>
  tutorials.filter((tutorial) => tutorial.track === track);

/** The tutorial after this one, across tracks, for the "Up next" card. */
export const nextTutorial = (slug: string) => {
  const index = tutorials.findIndex((tutorial) => tutorial.slug === slug);
  return tutorials[index + 1];
};

export const tutorialPath = (slug: string) => `/tutorials/${slug}/`;
