# 17.0.1 (347)

**Improved:**

- CLI & Agent: a new "Live preview for agents" setting lets you stop agents from starting a browser preview and putting its link in their answers. (Thanks, K. Oelfke!)
- Build Insights: if Xcode stores your DerivedData somewhere other than the default location, such as on an external drive, next to your workspace, or in git worktrees, add those folders under Settings > Build Insights so your builds show up and sync with your team. RocketSim keeps a folder when its drive is disconnected and reads it again as soon as the drive returns.
- Flows: the shared flow page has an evenly padded toolbar, a comment badge that floats next to its button instead of being cropped, and a dismissible tip that points reviewers to the comment button.
- Flow demo videos: the pointer no longer jumps or pops. It fades in before the first tap, glides from one tap to the next, follows swipes, and fades out after the last tap. When the app takes a while before the next step (typing, loading, scrolling), it fades out after the tap and fades back in near the next one.
- Videos recorded from the command line draw RocketSim's own touch pointer: the touch color and size from Settings, with its ring (turn the ring off with `--no-touch-stroke`).
- Screenshots: iPhone Duo screenshots with a device frame and "Optimized for App Store Connect" now export at the exact size App Store Connect asks for: 1398 × 2034 for the outer display and 2853 × 2007 for the inner display. Thanks to T. Sanders for the report.
- Onboarding: the Welcome page now leads with a single "Get started" button. The optional email field stays below it, and "Continue without email" appears as soon as you type an address, so it is always clear what each button does.

**Fixed:**

- Live preview: taps and swipes keep working after the Simulator restarts, and the picture no longer freezes on the screen from before the restart. (Thanks, K. Oelfke!)
- Browser preview: clicks no longer stop working while the simulator image keeps updating. If a click is not delivered, RocketSim now recovers the input by itself, and the diagnostics report shows the state of your browser previews.
- Deeplinks: "Run from Clipboard" and the other menu bar actions now open in the Simulator window that is in front, even when Xcode or another app is active, and pick the right device when two simulators share a name but run different iOS versions. Thanks to A. Zilbershtein for reporting this.
- Compare: adding a file with the same name as one you already compared no longer fails. RocketSim saves it as a numbered copy, like "Sample 2.png".
- Screenshots: App Store Connect screenshots taken through the fallback capture now come out as real JPEG files, matching the file name.
- Recording: exporting a recording to a file that already exists no longer fails.
- Duo: recordings that were rejected because of how their video timing is stored can now be opened in the editor.
- CLI: `rocketsim elements --at` and semantic taps on a point hidden behind a fullscreen dialog now answer with a clear "element not found" message and a hint to dismiss the dialog. Commands also pick up the iOS version of simulators selected in Device Hub more reliably.
- Browser preview: starting a preview on a high port that is already in use now falls back to the default range instead of failing.
- App Actions: deeplinks without a URL are now disabled in the menu and in Recent Builds, and "Rerun Last Action" skips them.
- Performance traces: starting a trace from Recent Builds while another one is running now says "Another performance trace is already active." RocketTrace results windows no longer get stuck re-laying out their bottom bar.

**Improved:**

- CLI: `rocketsim duo pose` now supports `tabletop` and `tent` for iPhone Duo, and `--angle` (0-180) with an optional `--orientation` sets any fold angle, so agents and CI scripts can check every Duo pose without Device Hub.

# 17.0.0 (346)

**New:**

- Thumbnails: a new "Thumbnail Appearance" section in the Captures settings lets you choose which side of the screen the capture thumbnails appear on and make them follow the screen your cursor is on. Thumbnails that are already showing adjust right away. The Welcome window now opens Settings in the regular Settings window, like the menu bar does.
- Thumbnails: fixed swiping a thumbnail away, where only the picture moved while its border stayed behind. Thumbnails also sit closer to the Dock, with a gap that follows the size of your Dock.
- Flows: shared pages expire after 30 days without activity, with a reminder email so you can keep a review open with one click.

**Improved:**

- Flows: reviewers can comment anywhere on a screen, not only on accessibility elements, and their comments stay visible as numbered pins on the flow. The thank-you after a first comment now invites more comments, and the cursor in comment mode looks cleaner. Owners get one email per round of comments, sent once reviewers have been quiet for 15 minutes, with sharper screenshot previews.
- Flows: share a flow online with one link, only when you choose to. Reviewers open a read-only page without installing anything, and can leave comments after confirming their email. You review every screen before publishing, can hide parts of a screen, see new comments in RocketSim, and stop sharing at any time. Sharing is off until you turn it on. Manage your shared flows from the Share panel (Touch ID is asked when you publish or unpublish) or at flows.rocketsim.app. The panel shows which email you are signed in with and lets you log out after unpublishing.
- Flows: clearer sharing errors with an error code you can copy and a Contact support option, and a new way to choose what to share directly on the flow page. Choose "Configure what's shared" to tick the screens to include and mask the ones that should stay private, and see exactly what reviewers will see. The email field no longer turns red while you type, and Publish shows its progress.
- Flows: publishing a flow for the first time no longer fails with an unclear error. RocketSim asks you to confirm your email, shows that it is waiting, and publishes your flow automatically as soon as you open the link. The confirmation page now confirms right away instead of asking for a second click. Contact support sends your message, and diagnostics only if you leave them on, straight from the Share panel, and replies go to your owner email.
- Agent Skill: you can now install the RocketSim Agent Skill for Cursor, Claude, Codex, and other agents even when their skills folder doesn't exist yet. RocketSim creates it for you, in onboarding and in Settings.
- Onboarding and Settings: simplified the command line tool and Agent Skill setup by removing the Flows example.
- Flows: share a flow online with one link, only when you choose to. Reviewers open a read-only page without installing anything, and can leave comments after confirming their email. You review every screen before publishing, can hide parts of a screen, see new comments in RocketSim, and stop sharing at any time. Sharing is off until you turn it on. Manage your shared flows from the Share panel (Touch ID required) or at flows.rocketsim.app.
- Recordings and exported videos: whites stay white on macOS 27 instead of coming out slightly gray, and colors match what you see in the Simulator.
- CLI: `rocketsim video record --flow <name> --touches --zoom > demo.mp4` records a polished demo video of a saved flow. The recording starts, the flow runs at a watchable pace, a human-like pointer moves from tap to tap and exactly with the slider it drags, and the recording ends when the flow does. The camera zooms in only where it helps, such as small controls and sliders, keeps the headline and main button of tall screens in view, and leaves the app name badge in place. When your app changes, record the flow again to get an up-to-date video.
- Recordings: swipes and drags sent by agents and flows now move in much finer steps, so sliders and scroll views follow the finger smoothly instead of jumping.
- Upgrade offers: clearer wording for the real discount on a full year, and the renewal price after a promotional year.
- Welcome-back offer: the offer now shows the real price, what a month works out to, and a discount that matches what the payment sheet shows. Returning subscribers are offered the yearly plan first.
- Settings: the About page is now a "RocketSim Pro" page that shows your plan, team license details, and payment status in one place. About RocketSim opens a redesigned window with an "Our apps" section that introduces RocketTrace and RocketData.
- Team licenses: improved reliability of license activation through a shared, redesigned activation window.
- RocketSim now requires macOS 26.0 or later.
- Captures: the watermark is gone. Screenshots and GIF frames stay clean, and only recordings made with the free version end with a short RocketSim card; Pro removes it.
- Thumbnails: the spacebar preview of a screenshot or recording now has a close button in its top-left corner, and recordings show playback controls with sound so you can play, pause, and scrub right from the preview.
- CLI: every command now answers about 0.2 s sooner, for RocketSim, RocketTrace, and RocketData.
- Flows: switch between your recorded flows from the Screens sidebar of the flow page, without going back to the list. The board changes in place, and your view settings stay.
- Flows: flows that start with the same flow, such as pin, rename, and delete after "open the chat menu", now show as one tree on the flow page. Open the first flow and choose Tree to see every branch fan out from the screen they share, with a note for menu items that no flow covers yet. The branches of a fork stack under each other, so the tree reads as branches instead of one long flow. `rocketsim flow verify <name> --branches` replays the whole tree.
- Flows: the flow page is now a live feedback canvas. Leave comments on screens and elements; when an agent is watching, the page shows it and each comment moves through Queued, Implementing and Done (or a question for you) as the agent works, with its notes next to the comment. No more copying prompts.
- Flows: screens are spaced further apart on the flow page, so you can see the line leaving each screen before its label.
- Flows: the flow page is tidier. The flow switcher is always in the Screens sidebar, also when an app has one flow, and a flow that has not run yet shows the same list of flows. The Screens header shows just the screen count, both sidebars float with the same margin, and the Distinct screens link is gone. `rocketsim flow open` and the flow list link now open the flow you ran most recently.
- Flows: the "Agent watching" status on the flow page is now a link to a guide on monitoring flows with an agent.
- CLI: filling in a form with one `rocketsim do` batch, such as email, password, and Sign In, is about 20% faster, and screen reads on apps with a tab bar are quicker.
- CLI: screen reads while the on-screen keyboard is showing are about 0.1 s quicker, because RocketSim no longer reads each key. Snapshots never list individual keyboard keys, so use `rocketsim interact type` to enter text.
- CLI: the agent skill now guides agents to fall back to a screenshot when an item is visible on screen but missing from the accessibility tree, such as in document pickers, and explains the default capture style and how to run multi-screenshot journeys. Thanks to S. Ratcliffe-Koopmans for the detailed feedback.
- Capture editor: the Convert button has more horizontal padding, and the playhead in the thumbnail strip now has a subtle shadow so it stays visible over light recordings.
- CLI: `rocketsim interact clear` empties a text field, and `rocketsim interact type --replace` swaps its text in one step.
- CLI: `rocketsim wait settled` waits until a sheet, picker, or navigation has stopped animating, and `wait element --type cell --index 3` waits for the third cell.
- CLI: `rocketsim interact tap --at 0.5,0.3` and `--grid 4x6 --cell 1` tap a spot on screen without coordinates in points, for screens without accessibility elements, such as the photo picker.
- CLI: `rocketsim elements --at 120,340` shows the element at one spot on screen, and `--normalized` takes fractions of the screen instead. It can find elements that a full screen read misses, such as content shown by the system.
- Flows: saved flows keep text typed into a regular text field readable, `flow` commands find the app in front more reliably, and `--about` texts that are too long now say how long they may be.
- Flows: `rocketsim flow sync --dir <folder>` keeps a folder of flows, such as one in your repository, in sync with RocketSim. It saves only the flows that changed, reports any file it could not save without stopping the others, and with `--prune` removes flows that are no longer in the folder. `--dry-run` shows what would change.
- CLI: `--file` and `--dir` now work with files anywhere on your Mac, and a file RocketSim cannot read explains how to pass it instead.
- Flows: the review page now shows one card per checkpoint in step order, and each image is the screen when the checkpoint passed. Use `?view=screens` for the previous one-card-per-screen board. (Thanks, Edward Sanchez!)
- Flows: saving a flow again with the same steps keeps its recorded run, and the reply says whether the run was kept or discarded.
- Flows: when something outside the flow closes a sheet mid-run, the failure now says the screen changed instead of reporting a missing element.
- Flows: the review link keeps working after RocketSim restarts, the page refreshes while an agent records, and an old link explains how to get a new one. `rocketsim flow open --new-link` replaces it.
- CLI: agents now get a hint to save a flow after navigating the Simulator, and a link to your saved flows, and the agent skill saves flows by default and shares the review link.
- Flows: CLI & Agent onboarding and settings now explain flows and include a copyable example prompt so agents know to record navigation and share the review link.
- Flows: compare one flow in light and dark, with different text sizes, or in portrait and landscape. Add `variant: appearance = light, dark` to a flow, run `rocketsim flow <name> --all-variants` (or `--variant appearance=dark`), and the review page gets a Variant menu in the sidebar to switch between the runs. RocketSim puts the Simulator back afterwards.
- RocketData: User Defaults now include App Group suites, which you can browse and edit like the app's own defaults.

**Fixed:**

- CLI: `rocketsim flow` replays of steps that tap a password field by type (`--type secureTextField`) no longer fail with element_not_found.
- CLI: the Simulator's accessibility is switched back on when a read comes back empty, for example after Xcode's device tools ended their session. Relaunch the app if it was running at that time.
- Flows: `flow save` and `flow fix` no longer refuse to write a flow because the test password is a word like `password` that also appears in a placeholder or field identifier.
- Flows: the checkpoint saved after a screen with a page sheet now checks the sheet, instead of the title of the screen behind it that is always visible.
- Connect: RocketSim no longer adds CoreUI "No theme registered" errors and similar image messages to your app's Xcode console. It now reads the app icon directly from your app bundle, and only once.
- CLI: `rocketsim interact rotate` now rotates an iPhone Duo, on whichever panel is showing the app, so folded and unfolded Duo layouts can be captured in landscape. Flows can use the `orientation` variant on an iPhone Duo as well.
- CLI: `rocketsim interact type` works again on Simulators whose first keyboard is the US English hardware keyboard, instead of refusing to type.
- CLI: `rocketsim video record` with the plain style now rotates landscape and mid-recording-rotation recordings correctly, and no longer leaves temporary files behind.
- Network conditions: RocketSim's network filter only accepts commands from RocketSim, and releases the filtered apps when RocketSim quits.
- Thumbnails: the capture thumbnail and the magnifier no longer leave keyboard and scroll monitors running after they close.
- Performance traces: cancelling a trace while RocketSim waits for RocketTrace no longer leaves the trace button stuck.
- Storage inspector: saving user defaults with accented or non-Latin text now stores the text as typed.
- Reliability: improved stability of the CLI connection, process output with non-ASCII text, keychain edits of iCloud items, and floating thumbnails on multi-monitor setups.
- Network Monitoring: requests your app sends right at launch are now recorded, and apps that load RocketSim Connect twice no longer lose every request or crash.

# 17.0.0

**New:**

- Flows: AI agents can now save the steps they take through your app as a named flow and replay it later with `rocketsim flow <name>`. Flows are reusable, can build on each other, and accept parameters. Passwords and other secrets are never stored in a saved flow.
- Flows: when a saved flow stops working, RocketSim tells the agent why, fixes what is safe to fix automatically, and repairs the rest with a single command.
- Flows: share a flow as a page on your Mac, protected by a private link. It shows real screenshots with an arrow from the tapped element, tab bar handling, an app card, Annotated and Clean views, a device bezel toggle, accessibility overlays you can hover and select, a Screens sidebar with the element tree, and pan and zoom.
- Flows: leave comments on a screen with pins, then use Copy prompt to hand them straight to your agent.
- Environment Toggles: preview how people with color blindness see your app. Pick Protanopia, Deuteranopia, Tritanopia, their milder variants, or Achromatopsia under Color Blindness Simulation, and RocketSim shows a live, recolored overlay on top of the Simulator. Your Simulator settings stay unchanged, and you keep interacting with your app as usual.
- CLI: `rocketsim location` lets agents list the locations you saved under App Actions (`location list`), apply one by name or identifier or set coordinates (`location set`), stop simulating (`location clear`), and check the last location RocketSim applied (`location current`). (Thanks, M. Lin!)
- CLI: `rocketsim interact rotate --orientation <portrait|portraitUpsideDown|landscapeLeft|landscapeRight>` rotates an iPhone or iPad Simulator and returns once the rotation is applied, so scripts can capture the landscape screen right away. It also works as a step in `rocketsim do`. (Thanks, P. van den Hamer!)
- CLI: agent taps and typing are faster. Typing no longer waits a fixed fifth of a second after the keys are sent, and screen reads skip navigation-bar checks that found nothing on the screen they last looked at.
- CLI: reads, taps, typing, and `rocketsim do` batches now answer in plain lines instead of JSON: a screen read is `@<screen>` plus one row per element, and an action answers with the new screen and only what changed on it. A full sign-in costs agents well under 200 tokens to read, less than half of before. Other commands keep their JSON, without the version and success fields that carried no news.
- CLI: commands that answer in JSON (`screen`, `wait`, `status`, `accessibility-audit`, `preview`, ...) now print their result directly instead of wrapping it in a `data` object, so agents read fewer characters and `url`, `findings`, or `not_covered` sit at the top level. Failures still answer `{"error":{...}}` and exit with code 1.
- CLI: screen reads no longer list the keyboard's own keys, its typing-predictions bar, or what the keyboard covers.
- CLI: `rocketsim elements` answers are shorter, so agents spend fewer tokens per screen read. Rows no longer repeat that an element is enabled, scroll bars are left out, and the answer skips details an agent already knows.
- CLI: `rocketsim elements` can filter its output with `--match`, `--role`, `--fields`, `--max-label`, `--exclude-chrome`, and `--merge-twins`, so agents only receive the rows they need and use fewer tokens. (Thanks, P. Krassay!)

**Improved:**

- CLI: password fields are now reported to agents as secure text fields, so they are recognized as sensitive. `--type textField` still matches them.
- CLI: improved reliability when agents replay and repair flows.
- CLI: actions return as soon as the screen stops moving. Taps, typing, and `rocketsim do` batches finish in a third of the time, and a typical tap now answers in under a second. RocketSim follows the Simulator's screen directly, without an extra video stream.
- CLI: after an action, `rocketsim` tells the agent the new text on screen, such as a status message or an error, so it often does not need another read. Keyboard keys and off-screen rows no longer pad the answer.
- CLI: typing into a field with an accessibility identifier is one step (`rocketsim interact type "text" --identifier name --screen latest`) and answers with the text the field now shows. Answers leave out empty lists and zero counts, so agents read fewer tokens.
- CLI: improved reliability when the Simulator shuts down or reboots while `rocketsim` is watching it.
- CLI: apps that are not ready for accessibility yet are read again instead of being reported as an empty screen.
- CLI: `rocketsim do --refresh-policy smart` finishes batches of coordinate taps and swipes about 35% faster, and typing text is faster as well.
- CLI: new `--settle quick|none` option on interact commands for agents that prefer speed over waiting for the screen to settle. Selectors now wait up to 1.5 seconds for their element by default.
- CLI: the bundled agent skill no longer asks agents to save the accessibility snapshot to a file first, which saves a step per screen read.
- CLI: taps by label and `rocketsim do` batches are faster. Screen orientation is read directly instead of through a helper process, `do` skips screen reads it does not need, and repeated coordinate taps no longer wait for a fixed delay each time.
- Improved reliability when previewing web pages, recording iPhone Duo, and completing purchases.

**Fixed:**

- Developer folder access: Macs that can't remember the permission no longer ask for it again at every launch, even when an older saved permission is left over. (Thanks, A. Singer!)
- Simulator Camera: apps that check `UIImagePickerController.isSourceTypeAvailable(.camera)` before showing their camera button now see the Simulator Camera as available, so camera flows are no longer hidden in the Simulator. This also covers the available media types and front and rear camera checks. Choosing `None` as the camera keeps reporting no camera. (Thanks, R. Aurbach!)
- Network Monitoring: the Diagnostics Report now includes how many requests and responses RocketSim Connect received per connection, and Connect reports in its debug log when it can't capture responses on a new iOS version, which makes missing responses easier to track down. (Thanks, R. Aurbach!)
- Connect: hover over the Connect status to see what it means.

**Fixed:**

- CLI: controls without an accessibility label, like the back button in the iPhone Duo side rail, now show up in `rocketsim elements` instead of disappearing. Unlabeled controls with an accessibility identifier are listed on a `!identifier|id|identifier` row, so you can tap them with `--identifier`. (Thanks, D. Munoz!)

# 16.9.1

**New:**

- Environment Toggles: preview how people with color blindness see your app. Pick Protanopia, Deuteranopia, Tritanopia, their milder variants, or Achromatopsia under Color Blindness Simulation, and RocketSim shows a live, recolored overlay on top of the Simulator. Your Simulator settings stay unchanged, and you keep interacting with your app as usual.

**Improved:**

- Status bar: the custom status bar controls and the 9:41 button now apply to the simulator you're using in Device Hub. The reset button uses a counter-clockwise icon and shows a tooltip. (Thanks again, E. Sanchez!)
- Location and Stage Manager: both now apply to the simulator you're using in Device Hub. (Thanks again, E. Sanchez!)
- Developer folder permission: "Set up permissions" brings the folder picker to the front, no longer freezes the app when pressed repeatedly, and explains what to do when macOS can't restore the saved folder access. (Thanks again, E. Sanchez!)
- Connect: Settings → Connect now shows when the last debug launch happened, so an old launch is no longer mistaken for a recent one.

**Fixed:**

- Drag & drop imports: dropping photos, videos, and other files on RocketSim's side window for Device Hub now imports them into the Simulator instead of silently doing nothing. (Thanks, F. G. Hernandez!)
- CLI: with a page sheet open, `rocketsim screen` now reports `modal: sheet`, and `rocketsim elements` hides the rows behind the sheet in the default modes (`--agent-mode debug` still lists them), so agents no longer tap rows the sheet covers. (Thanks, P. Krassay!)
- Physical devices: the side window now stays next to a physical device window, and screenshots keep working, while the iPhone screen isn't changing. Before, both stopped working a few seconds after the screen went still. (Thanks, A. Singer!)
- Physical devices: an iPad connected over USB now shows up as a connected device in RocketSim, like an iPhone does. (Thanks, D. Messing!)
- Recordings: Apple Vision Pro recordings are exported in landscape again instead of a portrait video with the footage squeezed into the top and black bars below.

# 16.9.0

**New:**

- CLI: `interact tap`, `focus`, `type`, `long-press`, `activate`, `wait element`, `snapshot`, and `do` steps accept `--identifier <id>` to target an element by its `accessibilityIdentifier`, which stays the same in every language. Read the identifiers with `rocketsim elements --agent-mode debug`. (Thanks, D. West!)

**Improved:**

- CLI: agent responses use fewer tokens. `interact` lists at most 5 `disappeared` entries (`disappeared_count` still reports the total), and `context.preview_url` is attached to the first response, when it changes, and every 10 minutes instead of to every response. The bundled agent skill now recommends ending a `do` batch with an `elements` step to get the resulting screen in the same call.
- Recordings: stopping a recording begins finalizing right away instead of first waiting for the recording window to update. The recording timer, capture thumbnail, and microphone list also redraw less often, so RocketSim stays more responsive while you record.
- Recordings: capturing touches no longer asks macOS for the frontmost app on every click and drag, which could stall RocketSim during busy recordings.
- Physical devices: resizing a physical device window no longer runs redundant layout passes, so resizing feels smoother.

**Fixed:**

- CLI: `rocketsim duo pose` now waits for the hinge animation to finish instead of returning `wait_timeout` while the hinge is still moving to the requested pose. (Thanks, P. Krassay!)
- CLI: `rocketsim elements` and `rocketsim wait keyboard` report the software keyboard as visible on iOS 26 and 27, instead of `hidden` while it is on screen. (Thanks, P. Krassay!)
- CLI: `rocketsim interact type` now enters text correctly on non-US Simulator keyboards, including German, French, British, Spanish, and Italian layouts with accented letters like `é`, and fails with the characters it can't type instead of reporting success with the wrong text. (Thanks, P. Krassay!)
- CLI: when the Simulator's accessibility is switched off, `rocketsim elements` now says so with the commands to fix it, and `rocketsim doctor` warns about it, instead of returning an empty element list. (Thanks, P. Krassay!)
- CLI: the tab bar buttons of SwiftUI apps now show up in `rocketsim elements` when the app runs in a language other than English, so `interact tap --label` works for them. (Thanks, P. van den Hamer!)
- Developer folder access: Macs set up from a migration, which kept an outdated Developer folder permission, no longer ask for the permission at every launch. RocketSim now renews the outdated permission automatically, or asks for it once more when it can't. (Thanks again, J. Sabater!)
- Opening two Simulators within a few seconds of each other no longer leaves the second one missing from RocketSim until another Simulator window opens or closes.

# 16.8.0 (339)

**New:**

- CLI: `rocketsim screenshot` and `rocketsim video record` accept the mesh gradients from the background picker, for example `--background aurora-drift`, `pastel-foam`, `lava-bloom`, or `indigo-nightfall`. An unknown name lists the valid ones.
- CLI: `--metadata` now renders the app icon, title, and subtitle badge, like the Post Editor does, from the most recent build on the Simulator. Use `--metadata-title`, `--metadata-subtitle` (an empty value hides the subtitle), and `--metadata-app <bundle-id>` to override the text or pick another installed app. The badge needs `--ratio` other than `auto`; RocketSim now says so, or that no app could be found, instead of leaving the badge out.
- Captures: customize screenshot and recording file names with pills for capture type, device, app name, inches, and date, in Settings > Captures. (Thanks, K. Strasser!)
- Capture editor: iPhone Duo screenshots get a strip of pose presets at the top of the Device section, drawn from your own screenshot. Pick Angled, Book, Laptop, Desk, or Tent in one click; the presets that show depend on whether you captured the Duo closed, half-folded, or open, and in which orientation.
- Capture editor: undo and redo (Cmd+Z) now work for every change in the editor, not only the 3D device: background, device bezel, frame color, touches, output settings, metadata, and the trim handles.
- Capture editor: the window shows the edited dot in its close button once you change something. Closing it with the red button, Cmd+W, or Escape then asks "Do you want to apply your changes?" with Apply, Discard, and Cancel. Without changes, Escape closes the editor right away. Discard also puts the remembered styling and touch settings back to what they were when you opened the editor.

**Improved:**

- Onboarding: a refreshed first-run flow with an optional email step on Welcome, a short demo of the RocketSim CLI and Agent Skill, and a guided CLI and Agent Skill install step that only continues once an Agent Skill is installed. Onboarding no longer ends on an empty window after a permission or install step.
- iPhone Duo: screenshots and recordings now show the device from straight on, like the Simulator and Device Hub, instead of from a slight angle. The fold still follows the hinge angle, from closed through book to open.
- iPhone Duo: the Horizontal Angle and Vertical Angle sliders now go all the way around the device: horizontal from -180° to 180° (180° shows the back) and vertical from -90° to 90° (straight down on the top or bottom edge). Dragging the preview turns the device faster, and `rocketsim screenshot --device-angle <yaw>,<pitch>` accepts the same ranges.
- iPhone Duo: new captures always open in the editor straight on, even if you turned the device in an earlier capture, and `rocketsim screenshot` defaults to straight on too. Change the angle in the editor or with `--device-angle`; Reset View Angle returns to straight on.
- Capture editor: the preview now fills the whole preview area, keeping the aspect ratio of the output, instead of leaving a margin or staying at its original size.
- Capture export: screenshots and recordings are always drawn on the GPU, including App Store Connect sizes, rotating recordings, and the Simulator bezel. If the GPU cannot draw an export, RocketSim now shows the reason instead of silently exporting a slower, lower-quality version.
- Capture editor: previews of screenshots and recordings now show exactly what the export produces, because both are drawn on the GPU. This includes recordings where you rotated the device, which preview with the device turning smoothly, and App Store Connect sizes. The timeline thumbnails use the same styling too. If the GPU cannot draw a preview, the editor now says why instead of showing a different-looking one.

**Fixed:**

- Improved reliability of Developer folder access: Macs that can't remember the permission no longer show the permission screen at every launch (you can still grant it from Recent Builds), and diagnostics reports now explain why the permission couldn't be saved. (This is for you, J. Sabater!)
- CLI: on iPhone Duo, taps, swipes, scrolls, and `interact activate` now reach the screen that is showing the app in the open and book poses, instead of silently doing nothing. Element positions and `canvasSize` match that screen's orientation, so toolbar items on the right are no longer hidden, and coordinates outside the screen now return a clear error.

# 16.7.1 (338)

**New:**

- iPhone Duo: choose the Star White or Night Sky finish in the Device Bezel picker for screenshots and recordings. Screenshots can switch finish in the editor, and a recording keeps the finish it was captured in. CLI: `--device-color <star-white|night-sky>` with `--bezel`.
- iPhone Duo: the capture editor previews screenshots live in 3D. Drag to turn and tilt the device, scroll or pinch to resize it, and double-click to reset the angle. The new Device section changes the fold, view angle, device size, and rotation. Arrow keys turn and tilt, `[` and `]` fold, and `0` resets the angle; VoiceOver describes the pose and can adjust it, and Edit > Undo reverts each change. CLI: `rocketsim screenshot --bezel device3d --device-angle <studio|front|yaw,pitch>` renders an iPhone Duo screenshot at a chosen angle; recordings ignore it.

**Improved:**

- When RocketSim cannot find the selected Simulator for accessibility features, the Accessibility tabs now say so and suggest restarting the Simulator and RocketSim, instead of showing "SimulatorControl error 4". Diagnostics reports now also record what RocketSim's Simulator list contained at that moment, so we can find out why a Simulator is missing. (Thanks, C. Jacobsson!)
- iPhone Duo: the 3D device in screenshots and recordings is now seen from a slight angle so the polished frame and side buttons show, with crisp metal highlights, a graphite Night Sky frame, and a dark glass bezel, instead of the flat head-on gray look.

**Fixed:**

- iPhone Duo: the hinge angle is tracked again after updating to Xcode 27.2 beta 3, so Device Hub folds, screenshots, and recordings follow the real fold angle instead of a flat device. RocketSim now reads the angle from the Simulator directly instead of through a `devicectl` command that newer CoreDevice versions removed.
- The "disabled while Device Hub is in expanded mode" message on the Comparing and VoiceOver Navigator panels is white again in light mode instead of unreadable black.
- The Magnifier in the Comparing window works for Simulators shown in Device Hub: it captures the simulator screen again, and its controls are enabled while Device Hub is in front. The coordinate label is also correct on secondary displays.
- CLI: `rocketsim screenshot --bezel device` and `rocketsim video record --bezel device` now always apply a real-device bezel, including for iPhone 18 Pro, iPhone 18 Pro Max, and iPad Pro 13-inch (M5). Before, they silently returned a bare screen unless you had picked a bezel for that device in RocketSim first, and `--frame-color` had no effect. An explicit `--bezel device` now uses your saved bezel color or the first bundled one, and fails with an `unsupported_target` error for devices without a bundled bezel. (Thanks, P. van den Hamer!)
- Exported recordings at 85 FPS or higher, such as 120 FPS iPhone Duo recordings, no longer open as slow motion in QuickTime Player and Photos. These exports are now saved as QuickTime movies, still named `.mp4`, that are marked to play at full speed. Trimming a recording and adding an end card keep this marking.
- Fixed a crash when the Become Pro screen reacted to an email subscription finishing in the background.
- Fixed RocketSim reporting a port conflict over and over when another process, such as a second RocketSim, already uses the Connect port.
- Fixed repeated errors when RocketSim kept looking for a Simulator that no longer exists, for example after it was deleted or Xcode was updated.
- Fixed errors reported when Xcode or its CoreSimulator was updated while RocketSim stayed open. Restart RocketSim to pick up the new Xcode.
- Fixed a rare crash when RocketSim looked up a Simulator from two places at once, for example while changing the iPhone Duo fold pose during a recording.
- iPhone Duo: screenshots and videos with a device bezel could come out much darker than the Simulator on macOS 27 beta. RocketSim now checks how the system renders the device and corrects the colors when needed.
- iPhone Duo: a missing 3D model in the selected Xcode is no longer reported as an error, and a failed Duo conversion now shows why it failed and suggests recording again.
- iPhone Duo: the editor's live video preview, which is still off by default, shows the device at its exported size, about 13% larger than the current recording preview.

# 16.7.0 (337)

**New:**

- CLI: RocketData ships `rocketdata` (status, doctor, apps, domains, items, item, search, changes), a bundled Agent Skill, and a CLI & Agent Settings sidebar. Storage reads are compact rs/1 rows with content hashes, `--since` unchanged, and secrets redacted by default.
- Accessibility: added a Color Filter control with grayscale and red-green, green-red, and blue-yellow color blindness filters and an adjustable intensity, plus a new Liquid Glass section with the Tinted toggle and an Opacity slider, including a reset button. The color filters and the opacity slider require Xcode 27 or later.
- Accessibility: added a StandBy toggle to show or hide StandBy on iPhone Simulators. Requires Xcode 27 or later.
- Accessibility side window: added a PRO Audit tab that scores the current screen, groups findings by rule, highlights affected elements, and copies a focused fix prompt for your agent. The score reflects how many rules pass, with Great, Good, and Needs work bands, and highlighted elements follow the Simulator screen as they move. The copied prompt tells agents to keep the layout unchanged, fix findings in one batch, and compare element frames before and after. Grouped tiles under a heading, text covered by a floating control, and controls that only overlap at the current scroll position are no longer reported as heading, contrast, or overlap problems, and content below the fold or beyond the edge of a SwiftUI scroll view or carousel isn't reported as stale. Offscreen findings are no longer reported for nodes VoiceOver can't reach, such as the children of a grouped control. A new heuristic rule, `non_descriptive_label`, flags labels that look like filenames or identifiers.

**Improved:**

- Renamed the Accessibility side window tabs to the more compact Toggles and VoiceOver labels.
- The VoiceOver tab now lists only what VoiceOver users can reach. Controls inside a combined row are no longer listed or highlighted, and a new Actions rotor shows rows with custom actions. The Landmarks rotor is replaced by Containers.
- Accessibility audit: `parent_child_conflict` accepts controls exposed as custom actions and reports controls that a combined row hides from VoiceOver. New heuristic rules `heading_trait_missing` and `selected_state_missing` flag section titles without the heading trait and tab or segmented controls without a selected state. Rules about VoiceOver output now skip controls VoiceOver can't reach, while touch target and contrast rules still check them.
- Accessibility audit: rule group headers in the side window now show separate error and warning counts instead of a single combined total.
- Accessibility audit: fewer false positives. Thumbnail caption strips, native controls (Toggle, Stepper, segmented controls) and system bar buttons, floating-control overlaps, contrast on photos, gradients, and system bars, headings in combined elements, and nested-label suggestions are handled more accurately. The audit also waits for the screen to settle first, and `data.not_covered` lists what it could not judge, such as `contrast_unverifiable`, `native_control_skipped`, `system_chrome_skipped`, `overlap_scroll_dependent`, and `unsettled_screen`.
- Accessibility audit: new heuristic rules flag label wording and decorative images. `label_style_punctuation`, `label_style_capitalization`, `label_style_too_long`, and `label_style_repetitive` flag sentence punctuation, lowercase or ALL CAPS labels, labels over 6 words or 50 characters, and repeated words or labels that repeat their container or neighbor. `image_possibly_decorative` asks whether a small icon next to matching whole-word text, or a full-screen background image, should be hidden from VoiceOver. Combined row labels are skipped only when child static text appears in the label, not for every comma. `accessibility-audit --format full` also returns `label_review`, a list of labels with their neighbors, so your agent can review whether each label makes sense without sight and is localized.
- CLI: `elements --agent` output adds `!actions|id|...` rows for elements that have custom actions. Every element, including the controls inside a combined row, stays tappable by id.
- The Accessibility side window now follows changes you make in the Simulator itself, such as switching Dark Mode or Increase Contrast, without polling. Requires Xcode 27 or later.
- Improved reliability of the Accessibility side window: Dark Mode, Dynamic Type, and the accessibility toggles now apply consistently, including on the iOS 27 Simulator. Bold Text, On/Off Labels, Inverted Colors, and Differentiate w/o Color are hidden on iOS 27 Simulators for now, and Button Shapes is now called Show Borders to match iOS.

**Fixed:**

- Accessibility audit: combined photo and video thumbnail labels no longer trigger `heading_trait_missing` when the accessibility frame covers the whole tile and the label includes a duration.
- CLI: commands that take `--udid` (such as `screen`, `elements`, `interact`, `screenshot`, and `duo`) now find a Simulator that was cloned and booted with `xcrun simctl`, without opening it in Simulator.app. RocketSim refreshes its device list from CoreSimulator when it doesn't know the UDID as booted, instead of waiting for a Simulator window. The `simulator_not_found` error now also explains how to check the UDID with `xcrun simctl list devices` and when to retry.
- Fixed a rare crash when several CLI commands or overlays read accessibility information from multiple Simulators at the same time, for example while running parallel `rocketsim elements` or `rocketsim wait` commands.
- iPad Pro and iPad mini in Device Hub no longer report that Device Hub is in expanded mode, so Comparing, Touches, and VoiceOver Navigator work again.

# 16.7.1 (338)

**Fixed:**

- Fixed iPhone Duo screenshots failing with "Capturing screenshot failed" after CoreSimulator restarted while RocketSim was running. RocketSim now reconnects to the Simulator and retries once.

# 16.6.0 (336)

**New:**

- Browser Preview can be opened from another Mac on the same network or a Tailscale tailnet with `rocketsim preview --lan`. This requires RocketSim Pro. The preview stays on localhost unless you opt in, listens only on the address it shows, and stops after 30 minutes without a connected browser. It is served over plain HTTP, so use it on networks you trust or over Tailscale.
- CLI: added `rocketsim accessibility-audit` to return structured accessibility findings for the visible Simulator screen, including labels, traits, hit regions, element structure, and optional heuristic contrast checks.
- Added real-device bezels for iPhone 18 Pro, iPhone 18 Pro Max, and folded and unfolded iPhone Duo.
- Added iPhone Duo capture support: screenshots and recordings capture both displays and the live hinge angle, and render the fold pose through Apple's 3D folding model in the app, editor, previews, and thumbnails. Renders follow the Simulator orientation with upright interface content, support transparent or custom backgrounds, and use an automatic ratio that stays compact while folded and expands when the device unfolds.
- CLI: iPhone Duo support. `screenshot` and `video record` render the fold pose for every styled bezel, including the Duo-only `--bezel device3d`. `duo pose` controls the simulator hinge directly (without Device Hub or macOS Accessibility permission), and `duo hinge` reports the hinge state and angle. Plain Duo screenshots capture the display that shows the interface (outer while closed, inner while open) in that display's orientation.
- Rotating an iPhone, iPad, or iPhone Duo Simulator while recording is now preserved and smoothly animated in editor previews, thumbnails, and exported videos.
- CLI: `rocketsim video record --open-editor` shows the floating thumbnail and opens the recording in the capture editor when it stops.
- Simulator Camera is now a metered Pro feature: free users can stream the Simulator Camera on 5 distinct days, after which streaming requires RocketSim Pro. Pro users stream without limits.

**Improved:**

- Browser Preview uses about 75% less CPU per streamed Simulator. Frames are now JPEG-encoded by the Mac's hardware video encoder and capped at 30 fps, and streams send about 80% less data to each browser.
- Browser Preview lowers its frame rate to 15 fps while any Simulator is recording, and recordings get priority when your Mac is busy, so previews never slow down a recording.
- Previews that no browser is watching, including the ones CLI agent commands start automatically, no longer stream or encode Simulator frames, so they leave RocketSim idle.
- Browser Preview skips accessibility refreshes while the screen is unchanged or the Simulator is recording.
- Recordings no longer contain bursts of repeated frames after a brief system stall.
- iPhone Duo touches, the grid, and the rulers now line up with the device in Device Hub when the Duo is closed or fully unfolded, instead of reporting that Device Hub is in expanded mode. The grid and rulers follow the orientation Device Hub draws, including after unfolding the Duo with the hinge control.
- Video exports with touches, bezels, or a watermark render frames in parallel and export faster, especially for landscape and rotating recordings.
- 120 fps recordings no longer drop frames while encoding.

**Fixed:**

- Network Monitor and RocketSim Connect no longer stay disconnected on Xcode 27 and macOS 27. The Xcode debugger hook now loads from RocketSim.app instead of RocketSim's protected app container, and existing installs are repaired automatically when RocketSim launches. If you installed the hook through Terminal, run the copied setup command again from Settings > Connect. (Thanks, L. Hurtado!)
- RocketSim Connect no longer crashes Xcode's debugger when you stop or re-run an app shortly after launch, and no longer skips your breakpoint on `UIApplicationMain`.
- CLI: installing the `rocketsim` command into `~/.local/bin` no longer fails with "The selected folder doesn't appear to be on your PATH", including on machines where the user isn't your main account (for example a CI user). (Thanks, G. Ambrozio!)
- Starting a Browser Preview no longer freezes RocketSim's interface for up to a second.
- CLI: `rocketsim video record` no longer fails for recordings larger than 10 MB (about 20 seconds at 60 fps). Large results are now handed over through a temporary file.
- Browser Preview sessions now stop when their Simulator is deleted.
- Fixed Simulator Camera (webcam) crashing on iOS 27.1 with an unrecognized `_isBravoVariant` selector on the mock capture device, and added matching compatibility shims for related private device queries. (Thanks, V. Pradeilles!)
- CLI: `rocketsim` no longer exits silently with signal 133/134 when invoked from Codex's default sandboxed shell. The installed launcher now returns an actionable `sandbox_unavailable` response, while the agent skill requests the required escalation up front. Existing CLI symlinks installed through RocketSim migrate automatically. (Thanks, U. Di Profio!)
- Fixed individual rulers that could no longer be removed by dragging them outside the horizontal or vertical ruler strip. (Thanks, A. Hershberger!)
- Fixed the Comparing reference image disappearing while interacting with the Simulator when "Always show windows" was enabled. (Thanks, M. Jahantark!)
- Physical device screenshots no longer time out when the live preview is already showing frames; RocketSim reuses the latest preview frame and surfaces clearer guidance when streaming stalls.
- Landscape and upside-down captures are now upright everywhere: thumbnails, screenshots, the capture editor preview, and exported videos, with touches drawn where you tapped.
- The grid overlay mask no longer rotates twice in landscape.
- RocketSim's Dock icon no longer appears while recording with touches, and recordings no longer leave an invisible full-screen window behind.
- CLI: `rocketsim video record` reports a clear error when the Simulator delivers no frames, instead of failing with "Cannot Open".
- RocketSim no longer crashes when a Simulator recording's simctl process exits before recording starts.
- Bezels, screenshots, and recordings work again for older Simulator devices such as iPad (6th generation), iPhone 7, and Apple TV, which previously failed with missing screen dimensions.

# 16.5.0 (335)

**New:**

- Added RocketSim Connect settings with connection status, LLDB setup diagnostics, manual setup commands, and an option to remove the Xcode debugger integration.
- Simulator actions that Xcode 27's Device Hub dropped are back: shake the device, toggle light/dark appearance, and simulate a memory warning. Find them in the menu bar's new Simulator submenu and in the Compare tab's six-button panel alongside Grid, Rulers, and Slow Animations.
- Shut down the active Simulator or every other booted Simulator from the Simulator submenu to reclaim the memory Device Hub keeps in use.
- All Simulator actions have assignable shortcuts under Settings > Shortcuts, so you can restore Simulator.app bindings like ⇧⌘A for appearance.
- Drag & drop imports are back for Xcode 27's Device Hub: drop `.apns` push payloads, root certificates, photos, videos, `.app` bundles, or links onto RocketSim's side window to import them into the active Simulator. The window turns into a dashed drop target while you drag, and a notification confirms what was imported.

**Fixed:**

- Keyboard shortcuts now work while Xcode 27's Device Hub is the frontmost app; previously they only activated for Simulator.app, so toggles like slow animations silently did nothing.
- Unrelated macOS Services no longer appear in RocketSim's app menu or block assigning their key combinations to RocketSim shortcuts.
- CLI agent flows are more reliable and token-efficient: batched interaction steps accept direct action aliases, fixed-duration waits stay inside `rocketsim do`, screen guards work with coordinate actions, duplicate labels support `--index`, large interaction deltas are compacted, ambiguous multi-Simulator targeting no longer guesses, and video recordings finalize on termination signals or after `--duration`.
- Improved LLDB hook script by removing redundant queries.
- Fixed the side window not appearing for Device Hub Simulators whose names include a hyphenated number (for example `17 Pro Max - 27`). (Thanks, M. Martino!)
- Direct-download builds once again embed Sparkle.framework, preventing a launch crash after installing or updating RocketSim.
- Fixed touch indicators appearing upside down in landscape recordings or vertically offset in recordings with an off-center device frame. (Thanks, S. Gardner and H. v.d. Ploeg!)

# 16.4.7 (334)

**Improved:**

- Screen Recording onboarding now explains how to clear a stale permission entry when System Settings looks enabled but RocketSim still cannot detect access, and diagnostics logs now separate preflight results from window-proof counts. (Thanks, E. Sanchez!)

**Fixed:**

- CLI: `rocketsim` commands now work for macOS usernames longer than 22 characters, which previously pushed the IPC socket path past the system limit and made every command fail.
- RocketSim no longer crashes on launch when its shared app group container is unavailable; it now keeps running with the CLI reported as unavailable.
- Simulator command failures now report their exit status and bounded, redacted error details, so repeated `simctl` problems can be diagnosed instead of all looking alike.
- Accessibility elements now load successfully for iOS 27 Simulators when using Xcode 27 RC.

# 16.4.6 (332)

**New:**

- Added support for the latest iPhone 18 Simulators.
- Browser Preview (beta): stream and interact with a booted Simulator from your browser via the new `rocketsim preview` CLI command, including an AI-native visual review workflow.
- Capture setting: open editor directly after recording a video to skip the initial conversion. (Thanks, Mustafa!)
- Added iPad Pro M5 device bezels.

**Improved:**

- Significantly reduced CPU usage while Simulators are running: recent-build scans are now debounced, scoped to the affected Simulator, and reuse cached container and DerivedData lookups instead of rescanning everything on every file change.
- Reduced CPU usage during agent (CLI) sessions: the annotated snapshot command reuses fresh accessibility snapshots, and the Accessibility overlay no longer runs its own refresh cadence while agent commands already deliver fresh data.
- CLI: compact `nav`/`act` snapshots omit keyboard keys, off-canvas elements, and duplicate text composites, reducing agent token usage.
- Engaged free users can now receive rating prompts, with a higher lifetime cap and cooldown between requests.
- CLI: agent commands now automatically keep a live browser preview available and include its URL in the `rs/1` response context.

**Fixed:**

- Fixed idle browser preview sessions continuously encoding Simulator frames and consuming CPU when no browser was connected.
- Fixed the physical devices window becoming too narrow by enforcing a minimum width of 300.
- Fixed recent build names remaining dark while highlighted in the menu bar menu. (Thanks, E. Sanchez!)
- CLI: simulator commands now resolve the single booted Simulator when no Simulator window is focused (e.g. headless `simctl boot`), suggesting `--udid` when several are booted.
- CLI: `interact` now reports `screen_changed` from actively refreshed snapshots, so change detection reflects the post-interaction screen.
- CLI: `wait keyboard` accepts `shown` as an alias for `visible`.
- CLI: selectors matching one actionable element wrapped in non-actionable containers resolve automatically instead of returning `multiple_matches`.
- CLI: stale Simulator services are refreshed once before returning typed Simulator or accessibility recovery errors instead of a generic `execution_failed`.
- Physical-device version mismatch errors now explain how to restore compatible Xcode and device support.
- Recovered RocketSim Connect app relaunches are no longer counted as connection failures.

# 16.4.5 (331)

**New:**

- Added a Performance Trace side-window tab for starting and stopping eligible Simulator and physical-device RocketTrace recordings directly from RocketSim.

**Improved:**

- The Performance Trace tab now shows the selected build configuration, clearer RocketTrace guidance, and more compact native controls.
- Performance Trace recordings now show each launch stage in RocketSim, prevent duplicate starts, retain the recording timer through app reinstalls and reconnects, and hand off to RocketTrace for processing after Stop.
- LLDB RocketSimConnect improved for slow launches that occasionally happen on busy machines.
- The Performance Trace tab now explains what RocketTrace is when it is not installed, and tells you whether RocketTrace needs to be opened, updated, or restarted instead of showing one generic connection message.
- The Performance Trace tab now explains how to fix a build that RocketTrace can't record because its dSYM is missing or mismatched, with a Learn More link and a Start Again button.
- The Performance Trace tab now lists only Release and other optimized builds from Xcode, including ones that aren't installed on the Simulator yet, since Debug builds are too slow for reliable traces. When there are none, it explains how to create one with Product → Profile and links to RocketTrace's documentation.
- Performance Trace progress steps now use the same rounded black card as the recording state, with a spinner and a Cancel button until recording starts. Cancelling while RocketTrace prepares needs the latest RocketTrace.
- Diagnostics reports now include a RocketTrace chapter with the installed copies, running state, and recent connection history to help troubleshoot the Performance Trace tab.

**Fixed:**

- Fixed the Performance Trace tab keeping a previous build's failure after selecting another build, and changing the selected build or following newly appearing builds while a trace is running.
- Fixed the Performance Trace tab repeatedly checking a live RocketTrace connection and offering to start when its Recorder Companion could not be reached.
- Fixed the Performance Trace tab requiring a RocketSim restart before recognizing an updated RocketTrace Recorder Companion.
- Fixed selected builds being rejected as unavailable when starting a RocketTrace recording. The tab now falls back to launching the existing installation when its local Xcode build is gone.
- Fixed RocketSim onboarding windows appearing while app-hosted tests run in the background.
- Fixed the Screen Recording permission alert repeatedly appearing after opening System Settings or denying access. (Thanks, E. Sanchez!)
- Fixed RocketSim occasionally asking you to select Xcode again after access had already been granted. (Thanks, H. v.d. Ploeg)
- Fixed the side window not appearing for Simulators booted in Xcode's Device Hub after RocketSim launched. (Thanks, E. Sanchez and S. Figlie!)

# 16.4.4 (329)

**New:**

- Added iPad A16 device bezels (Thanks, H. v.d. Ploeg!)
- Physical-device preview windows now match Simulator's Command-1/2/3/4 Physical Size, Point Accurate, Pixel Accurate, and Fit Screen modes.
- The side window now always appears for Simulators in Xcode's Device Hub, including in expanded mode.

**Fixed:**

- Fixed a crash that could occur while recording export progress was updating in a floating capture thumbnail.
- Fixed a crash that could occur when the Simulator side window's spring animation received an invalid or stale window frame.
- Improved Magnifier stability and performance during rapid movement and zoom changes.
- Fixed the optional RocketSim Connect setup prompt reappearing after being dismissed.
- Fixed the Simulator side window appearing incorrectly when switching Spaces.
- Fixed launch arguments, including locale overrides, for apps on physical devices.
- Fixed captures, recordings, and touch indicators using the wrong orientation after rotating a Simulator.
- Fixed deeplinks and push notifications switching from Device Hub to Simulator.app.
- Fixed relaunching apps with a locale or time zone occasionally deadlocking.
- Fixed RocketSim Connect occasionally stranding an app launch paused at UIApplicationMain when the debugger briefly auto-resumed during Connect setup.
- Fixed RocketSim occasionally crashing when it became active after the sales window was closed.
- Fixed `rocketsim interact tap <x> <y>` resolving to an accessibility press on the enclosing element instead of delivering a true point-precise touch, which made taps inside large custom-drawn views (such as a SwiftUI `Canvas` exposed as a single accessibility element) land on the wrong target. Raw-coordinate taps now always dispatch a HID touch at the exact point; use `interact activate` when you need accessibility activation semantics. (Thanks, S. Gardner!)
- Fixed agent coordinate handling on landscape simulators: raw-coordinate taps, swipes, and gestures are now rotated from interface space into the device's portrait-native HID space, so they land where `elements` frames say they will. (Thanks, S. Gardner!)
- Fixed `rocketsim screenshot` and `rocketsim snapshot` returning a transposed portrait-native framebuffer on rotated simulators. PNGs now always come out upright in interface orientation, matching the `elements` coordinate space. (Thanks, S. Gardner!)
- Fixed `rocketsim elements` silently omitting accessibility elements with very small frames. Elements as small as 1x1 points are now included so hidden test-instrumentation elements stay readable; elements with accessibility content but a zero-size frame are reported via a `zero_size_elements_omitted` perception row instead of disappearing without a trace. (Thanks, S. Gardner!)
- Fixed sibling accessibility elements with identical rendered text being collapsed into one in `rocketsim elements` output. (Thanks, S. Gardner!)
- Fixed malformed Simulator accessibility responses crashing RocketSim instead of reporting accessibility as unavailable.
- Fixed disconnected CLI sockets terminating RocketSim while it was writing a response.

**Improved:**

- RocketSim Connect setup now makes it clear that it also enables Simulator Camera. (Thanks, C. Jacobsson!)
- Diagnostics reports now identify the outcome of the latest RocketSim Connect LLDB injection and which recovery paths were needed.
- Agent `elements` output now exposes the app-supplied `accessibilityIdentifier` per element in debug mode, and cross-snapshot element identity incorporates it so same-labeled elements no longer collide in `interact` deltas. (Thanks, S. Gardner!)
- Fixed Build Insights syncing remaining disabled after license validation refreshed stale cached license metadata.
- Fixed Xcode selection failures showing a misleading user-directory warning instead of explaining why the selected Xcode could not be used. (Thanks, H. v.d. Ploeg!)
- Fixed subscription purchase sheets sometimes omitting the Subscribe button by anchoring StoreKit confirmation to the originating RocketSim window.
- Fixed Simulator-linked windows failing to load device frame information when modern Xcode resources could only be found in the shared Developer directory.

# 16.4.3 (328)

**New:**

- Touch pointer size can now be adjusted from Captures settings. (Thanks, J. Williams!)

**Fixed:**

- Fixed truncated action button labels on the Unlock Pro Recordings floating thumbnail by wrapping the dual CTAs onto two lines.
- Fixed touch strokes appearing inconsistently between capture previews and exported recordings. (Thanks, J. Williams!)
- Fixed an empty black circle appearing on the side window's More button. (Thanks, H. v.d. Ploeg!)
- Fixed App Store Connect rejecting App Previews exported with the "App Store Connect" option enabled. Those recordings were encoded as HEVC and could keep the recording's frame rate, while App Store Connect only accepts H.264 at up to 30 FPS. (Thanks, L. Mikusiak!)
- Fixed deeply nested VoiceOver Overlay elements consuming too much horizontal space by capping their indentation.
- Fixed touch indicators following mouse movement after releasing a touch in recordings without Touch Attention enabled. (Thanks, J. Scalo!)
- Fixed touch indicators being absent from recordings of Simulators hosted in Xcode's Device Hub.
- Fixed touch indicators drifting out of sync with the recording when video stream startup was slow. Touch timestamps are now anchored to the video's own timeline.
- Fixed RocketSim Connect's LLDB hook injecting into app-hosted test runs, which could pause snapshot tests at `UIApplicationMain` and surface duplicate Objective-C class warnings. Test hosts are now excluded by detecting loaded XCTest runtime modules. (Thanks, M. Caron!)
- Fixed a race in RocketSim Connect's LLDB hook that could leave app launches paused at `UIApplicationMain` until manually continued, with Connect never attaching. The loader now captures the launch thread identity before resuming and safely recovers its own stops without ever touching user breakpoints or pauses. (Thanks, M. Heiberg and R. Mirzoyan!)
- Fixed RocketSim Connect's LLDB hook suspending background threads while running to `UIApplicationMain`, which could permanently deadlock apps that wait on background work during startup (for example analytics SDK or telephony setup). The run-to-main plan now keeps all threads running.
- Fixed RocketSim Connect silently skipping injection on Xcode 26.3, intermittently pausing launches on Xcode 27 beta 5, and rejecting apps whose executable name differs from their `.app` bundle name. (Thanks, E. Baba!)

# 16.4.2

**New:**

- RocketSim Connect onboarding validation can now be skipped.
- App Store Connect-optimized recordings now show a warning when their duration falls outside the accepted 15–30 second App Preview range.
- The `rocketsim` CLI now resolves simulators through Device Hub, so agent commands and `rocketsim doctor` find booted Simulators regardless of whether they run in Simulator.app or Xcode's Device Hub.
- RocketSimConnect now loads efficiently via a LLDB init file. Optimized for both Xcode 26 and 27.
- RocketSimConnect initialization is faster and more optimized.

**Fixed:**

- Fixed RocketSim keeping macOS capture and Mic Mode indicators active while Simulator Camera was idle. (Thanks, E. Sanchez!)
- Fixed `rocketsim network` commands hanging indefinitely when the Network Extension was not yet approved or responding. They now fail fast with a clear error telling agents whether user approval or a retry is needed.
- Fixed CLI network failures corrupting the Networking window's status indicator.
- Fixed `rocketsim wait` reporting a misleading timeout when the accessibility backend itself was failing. The underlying error is now surfaced so agents can recover instead of retrying a wait that can never succeed.
- Fixed agent commands hanging or crashing against Xcode 27 Simulators. Accessibility limitations of the iOS 27 runtime are now reported as clear, immediate errors, while taps, hardware buttons, and screenshots keep working.
- Fixed `rocketsim interact biometric` not completing Face ID match and non-match requests.
- Fixed coordinate-only agent batches requiring an accessibility snapshot, allowing them to keep working when accessibility data is unavailable.
- Fixed long recent deeplink arguments being truncated. Recent arguments now preserve their full text, wrap into multiple rows, and keep up to six entries in a vertically scrollable history.
- Fixed long clipboard deeplinks being truncated at the end, so both their menu item and history entry preserve the URL's beginning and end.

# 16.4.1

**Fixed:**

- Fixed RocketSim crashing while agent commands read accessibility elements from Xcode 27 Simulators whose cryptex runtime metadata is unavailable, restoring agent functionality for affected booted Simulators. (Thanks, Skwiggs & S. Houtzager!)

# 16.4.0

**New:**

- Recent Builds now supports launching, terminating, relaunching, and uninstalling apps on physical devices connected over USB.
- Deeplinks and universal links can now be tested directly in apps installed on physical devices connected over USB.
- Location actions now work on physical devices connected over USB, including fixed coordinates, saved routes, and built-in scenarios.
- Apps on physical devices connected over USB can now be relaunched with a selected locale.

**Fixed:**

- Fixed RocketSim Connect's LLDB support for Xcode 27, restoring automatic network monitoring setup.
- Fixed the onboarding window becoming extremely tall on macOS Tahoe, which could place its controls beyond the visible screen. (Thanks, B. Cerceo!)
- Fixed the RocketSim app icon showing up in the Dock after a recording or screenshot thumbnail appeared, and staying visible after the thumbnail was dismissed. (Thanks, M. Townsend!)
- Fixed screenshots and video captures using an oversized corner radius for iPad device bezels. (Reported by C. Chlach)
- Fixed a crash when CoreSimulator temporarily returned incomplete Simulator runtime or device metadata. (Thanks, P. vd Hamer!)
- Fixed captures appearing black when switching from a device bezel to the Simulator bezel in the post-capture editor. (Thanks, P. Friese!)

# 16.3.0

**New:**

- The `rocketsim` CLI can now enable Airplane Mode and Network Speed Control profiles like 3G and 100% loss, allowing agents to test offline and poor-network app handling. (Thanks, N. Kurpas!)
- The `rocketsim` CLI can now activate accessibility-only elements using `interact activate`, enabling agents to open hidden debug menus and controls that do not respond to coordinate taps. (Thanks, J. Boulter!)
- The `rocketsim` CLI now supports two-finger tap and long-press gestures using `--touches` / `--number-of-touches`, making it possible to automate multi-touch simulator interactions. (Thanks, J. Boulter!)
- RocketSim Connect installation is now done automatically via LLDB init file.
- RocketSim's main window can now be opened from the status bar menu.

**Fixed:**

- Fixed the macOS Screen Recording permission dialog showing multiple times at launch when access was not yet determined. The system prompt now only appears after pressing the "Open System Preferences" button on the permission onboarding screen.
- Fixed the macOS Screen Recording permission dialog reappearing on the first launch after a previously granted permission was revoked or reset.
- Fixed copying recordings and screenshots from the floating thumbnail after "Save on copy" was enabled. RocketSim now publishes a staged clipboard file with the saved capture name instead of a temporary file that is cleaned up immediately after copying. (Thanks, A. Plotnikov!)
- Fixed copied captures placing only a display name on the clipboard in some cases, ensuring the actual file URL is available for pasting.
- Fixed VoiceOver overlay navigation activation to use accessibility activation before falling back to coordinate taps, so hidden accessibility-only elements can be opened with Enter or double-click in navigation mode. (Thanks, J. Boulter!)
- Fixed a crash in accessibility element recovery by serializing point lookups that can otherwise tear down shared AXP translation objects concurrently.
- Fixed RocketSim no longer reappearing next to the Simulator after macOS temporarily reports the Simulator window as too small during Stage Manager switches. (Thanks, K. Jężak!)
- Fixed duplicate Pulse class warnings when apps link Pulse directly by namespacing RocketSim's embedded copy of Pulse.
- Fixed microphone recording cleanup when a recording is stopped while it is still launching, preventing RocketSim from keeping the macOS microphone indicator active after cancellation. (Thanks, P. Friese!)
- Fixed physical-device recordings not offering recent app metadata choices in the capture editor when no Simulator-specific metadata could be resolved. (Thanks, P. Piella!)
- Fixed the Recent Builds side panel not showing builds when simulators run in Device Hub instead of Simulator.app. (Thanks, J. Sherlock!)

# 16.2.0

**Improved:**

- Unknown Simulators are now handled better with an option to report an issue.

**Fixed:**

- `AVCaptureSessionDidStartRunning` is now posted by Simulator Camera sessions. (Thanks, A. Singh!)
- Fixed Simulator Camera crashes when apps configure exposure or observe still-image stabilization state. (Thanks, A. Daniel and F. Byaruhanga!)
- Fixed Simulator Camera preview-layer crashes caused by UIKit sending view-environment selectors to RocketSim's preview store. (Thanks, M. Richman!)
- Flutter's official camera plugin can now recreate RocketSim mock cameras by unique ID. (Thanks, Baptiste DUPUCH!)
- Added an environment variable and a `None` camera option to make Simulator Camera behave as unavailable when apps need their default no-camera fallback. (Thanks, I. Orlov and Stéphane!)
- Simulator Camera sample buffers now respect requested pixel formats and video orientation when delivering frames to apps. (Thanks, A. Singh!)
- Fixed RocketSim Connect showing stale or empty network data after relaunching your app. The Network Monitor now follows the latest live run instead of staying on a previously selected or empty session, unless you deliberately pin an older session. Connect diagnostics reports also now record connection reset reasons and ECONNRESET details for faster support triage. (Thanks, Luis Canto Hurtado!)

# 16.1.0

**New:**

- Added official support for Xcode 27 & Device Hub.

**Fixed:**

- Fixed an unknown Simulator error from showing up without a way to escape.
- The Screen Recording permission window no longer keeps reappearing at launch and during usage when access is already granted. RocketSim now confirms the permission through ScreenCaptureKit (the same API used for capturing) and only re-prompts on a genuine denial, instead of trusting a stale `CGPreflightScreenCaptureAccess` "denied" that could occur on macOS Sequoia and Tahoe. (Thanks, A. Afif and K. Matzka!)
- Better cleanup of unused captured assets.
- Fixed iPhone 17 device-frame exports rendering clipped shadows. (Thanks, Ben!)
- Fixed iPhone 17 MP4 exports rendering the screen content with a slightly mismatched corner radius compared to the device bezel. (Thanks, C. Swapp!)

# 16.0.4

**New:**

- Recordings with Simulator and microphone audio now export as a single playback-compatible audio track by default, with a new setting to keep separate tracks for post-production. (Thanks, P. Friese!)
- Connected physical devices can now be opened manually from the new status bar `Connected Devices` menu, with a new setting to keep device detection enabled without automatically opening preview windows. (Thanks, Matthew Loewen!)

**Fixed:**

- Fixed the RocketSim Pro paywall showing free-trial copy for discounted yearly purchases that charge immediately. (Thanks, Damir Štuhec!)
- Fixed a stuck Simulator recording that could only be ended by quitting RocketSim: rapidly tapping the stop button while a long recording was finalizing used to spawn parallel stop pipelines, growing memory to over 1 GB and never releasing the recorder. Stops are now idempotent. (Thanks, D. Skwiggs!)
- Fixed exported videos showing a device bezel shadow that could slowly grow in some players by clearing reused compositor buffers before drawing each frame. (Thanks, C. Swapp!)

# 16.0.3 (317)

**New:**

- Agent interactions now support portrait-upside-down Simulator orientation, keeping taps, gestures, and annotated snapshots aligned for CLI-driven workflows. (Thanks, P. Ruzman!)
- The `rocketsim` CLI can now answer Simulator Face ID prompts using `interact biometric match` or `nomatch`. (Thanks, P. Ruzman!)

**Fixed:**

- Agentic Coding in Xcode Agent Skill installation now also supports Xcode's Codex assistant.
- Fixed a crash when starting Simulator recordings with microphone capture while the selected input device exposes an unsupported multi-channel audio format. RocketSim now records microphones directly through AVFoundation so multi-channel USB interfaces keep working. (Thanks, Sebastian and S. Grunewald!)

# 16.0.2 (316)

**New:**

- Microphone recording now works for physical devices.
- Agent Skill installation now includes an explicit Agentic Coding in Xcode option for Xcode's built-in coding assistant. (Thanks, C. Pothaar)
- Location app actions now support long-pressing the map to use selected coordinates as waypoints, with a Follow roads toggle for direct off-road routes. (Thanks, D. Yoo!)

**Fixed:**

- Fixed Physical Devices live previews appearing too bright by rendering captured frames through a Metal/Core Image SDR pipeline. (Thanks, T. Hensel!)
- Fixed Simulator recordings failing after Xcode was updated while RocketSim kept running by refreshing stale Simulator control state and retrying once. (Thanks, H. van der Ploeg!)
- Fixed RocketSim agent CLI setup guidance so agents recover when their shell `PATH` cannot see an already-installed `rocketsim` command. Diagnostics reports now include Command Line Tool install state for faster support triage. (Thanks, J. Sherlock!)
- Fixed `rocketsim doctor` reporting `cli_on_path` failures or warnings even when the CLI was correctly installed and on PATH. The check now uses the CLI's own resolved executable path, so installs in PATH locations that aren't visible to the sandboxed RocketSim.app (such as `/usr/local/bin`) report correctly, including when launched as a bare `rocketsim` command. (Thanks, D. Bertrand!)
- Fixed Command Line Tool installation rejecting `~/.local/bin` even when that folder is on the user's terminal `PATH`. (Thanks, Daniel Yoo!)

# 16.0.1

**New:**

- The side window now provides visual feedback for Simulator App audio and microphone audio.
- Video editor now shows a waveform if audio was recorded.
- Trim handle now shows a trim mouse cursor on hover.
- User Defaults Editor now contains a manual refresh button. (Thanks, O. Okbay)
- Added zoomed annotated snapshots to the `rocketsim` CLI using element IDs, labels, types, or values, making visual target-finding easier for agents.
- Discarding a capture now asks for confirmation and moves files to the Trash, making accidental deletes recoverable.

**Improved:**

- Agent CLI workflows now require fewer repeated approvals and support smarter refreshes and faster wait polling.
- RocketSim agent guidance now reserves `rocketsim doctor` for setup troubleshooting, and doctor reports the sandbox accessibility fallback as a passing fetch route.
- Video editor previews now play recorded audio alongside the waveform.
- Snapshot zooming now uses device-aware scale detection and clearer error reasons for offscreen or zero-area elements.

**Fixed:**

- Capture editor inspector settings are now remembered across captures and stay in sync with the floating capture controls. (Thanks, E. Sanchez!)
- Optimized window server usage, reducing CPU consumption. (Thanks, S. Vieira)
- Fixed the macOS menu bar microphone indicator staying lit after stopping a Simulator recording with the microphone enabled.
- The Command Line Tool install confirmation sheet now renders correctly in dark mode. (Thanks, H. v.d. Ploeg & L. Mehlig!)
- Video editor previews now appear immediately while fallback frames, seeking, and trim thumbnails continue loading in the background. (Thanks, E. Sanchez!)
- Fixed trim selections not being applied when exporting MP4 or GIF recordings.
- Fixed physical-device side windows disappearing after switching away from RocketSim and back.
- Fixed physical-device streaming matching for USB devices whose capture identifiers do not match their UDIDs.
- Fixed landscape support for physical device streaming windows.
- Fixed duplicate Simulator names resolving to the wrong window by using runtime suffixes in window titles.
- Fixed crash when getting an appIcon with iOS 26 Simulator (Thanks, jaecheoljung)

# 16.0.0 (312)

**New:**

- RocketSim now supports connected physical iOS devices: USB-connected iPhones appear in live preview windows with side-window controls, screenshots, disconnect-safe video recording with audio, comparing overlays, and device-specific window positioning.
- Added Physical Devices settings for USB support, network-detected devices, and ignored devices, including an in-window option to hide a device you do not want RocketSim to manage.
- Added a dedicated `CLI & Agent` settings page with installers for the bundled `rocketsim` command line tool and agent skill. The CLI installs as a symlink into a folder you pick on your PATH, so App Store updates keep it up to date automatically.
- Added `rocketsim doctor` to verify the CLI install, RocketSim app discovery, IPC reachability, simulator state, accessibility fetch route, and snapshot-store readiness before you hand control to an agent.
- Added `rocketsim screenshot` as a plain PNG fallback command for agents and automations that need visual context.

**Improved:**

- VoiceOver overlay is now faster and more complete, including elements like tab bars and nav bars. CLI performance improved by 25x.
- Physical device windows are more reliable and polished, with dark preview chrome, full-bleed device bezels, corner resizing, restored window positions, cleaner USB discovery, and improved reconnect behavior.
- The agent protocol now emits one consistent `rs/1` JSON envelope with typed errors across `elements`, `screen`, `interact`, `wait`, `do`, `snapshot`, and `doctor`, making it easier for external agent skills and automations to consume reliably.
- Agent interactions are now more robust: `interact` settles against fresh snapshots, stale `--screen` hashes fail fast, screen-change waits advance to fresh snapshots, coordinate swipes route through real HID gestures, and `interact scroll` can resolve the nearest scrollable ancestor from a visible child element.
- Agent snapshots now surface sparse web content, perception recovery hints, and ambiguity hints for duplicate labels so agents can recover with visual fallback when accessibility data is incomplete.

**Fixed:**

- Fixed RocketSim Connect payload handling running on the main thread, reducing profiling noise and avoiding unnecessary main-thread compression work in linked apps. (Thanks, K. Titov!)
- App Actions add/edit sheets now always render in dark mode, matching the rest of RocketSim's floating UI. (Thanks, L. Tuss!)
- App Actions configurations shared via Git no longer regenerate identifiers on every launch, eliminating noisy diffs across team members and making the JSON file safe to commit. Locations are now imported from the file as well. (Thanks, N. Yun!)
- Network Monitoring now reconnects reliably after rerunning a simulator app without needing to restart RocketSim. (Thanks, Tonni Hyldgaard!)
- Fixed recordings automatically exporting visible touch indicators even when touches were turned off, while still keeping captured touches available in the post editor for retrospective enabling. (Thanks, G. Gerber!)
- Fixed automatic breakpoint installation for RocketSim Connect. (Thanks, L. Hurtado!)
- Fixed the Voice Over overlay getting stuck without elements when the active Simulator window was temporarily unavailable. (Thanks, A. Mohamad!)
- Fixed device bezels for iPhone 14 Plus, iPhone 15 Pro, iPhone 15 Pro Max, iPhone 16 and iPhone 16 Plus rounding the screen content with the wrong radius, which left a transparent halo at the corners.

# 15.1.0 (311)

**New:**

- Deeplinks can now prompt for a single argument by using {ARGUMENT} in the URL, including quick relaunch pills for your most recently used values. (Thanks, H. v.d. Ploeg!)
- Holding `Cmd` over the floating side window now swaps the more button for a quick minimize button, making it faster to get RocketSim out of the way. (Thanks, T. MacDonald!)
- The Network Monitor now shows connected app logs alongside network requests, making it easier to correlate app activity with request traffic.
- Recordings now show both touch points during Option-key pinch and rotate gestures, matching the Simulator preview more closely. (Thanks, R. Labs and E. Sanchez!)
- The floating thumbnail has become a little bit bigger for a better presence on larger screens.

**Fixed:**

- Fixed a crash that could happen while exporting MP4 and GIF recordings on macOS 15. (Thanks, Bacil!)
- Fixed app group plist discovery for simulator apps so Recent Builds and User Defaults lists now show app group preferences correctly. (Thanks, Daij-Djan!)

# 15.0.3 (310)

**New:**

- Added a `Reset Keychain` quick action to the Recent Builds side window so you can clear a Simulator app's keychain without leaving RocketSim.

**Improved:**

- Build Insights now avoids unnecessary Core Data work and log reloads, improving responsiveness and reducing background churn.
- App Actions settings now reuse in-memory data instead of issuing extra fetches, making the settings screen more efficient.
- RocketSim Connect session lookups now happen off the main context during reconnect and new-run detection, reducing UI blocking.

**Fixed:**

- Fixed landscape MP4 recordings being generated incorrectly when using landscape orientation with device bezels. (Thanks, A. Machen!)

# 15.0.2 (308)

- Fixed a small issue happening on launch.

# 15.0.1 (307)

**Improved:**

- Capturing screenshots performance is now faster

**Fixed:**

- Fixed a crash that could happen while exporting transparent videos. (Thanks, D. Kroese!)
- Fixed a crash that could happen while capturing screenshots repeatedly after each other. (Thanks P. Bohomolnyi, A. Vivo!)
- Screenshots and videos now use the active simulator when multiple Simulator windows are open. (Thanks, M. Loewen!)
- Grammar mistake in Diagnostics alert (Thanks, D. Kroese!)
- Orange dot in status bar won't show up when general setting isn't changed (Thanks, A. Hershberger!)
- Changing the output ratio in the capture editor now updates the bezel picker to reflect the required device bezel. (Thanks, Pol!)
- Camera permission is no longer requested on launch or repeated from simulator-driven camera activity. RocketSim now only asks after pressing `Authorize Camera Access`. (Thanks, R. van Weersel, P. Tremadio, Chuck!)
- Spacebar now plays and pauses video previews in the post editor. (Thanks, Pol!)

# 15.0.0 (306)

**New:**

- There is now a post editor for screenshots and videos.
- Added a grid/list layout toggle to the deeplinks and push notifications action list for easier navigation.
- Networking features (speed control and network monitor) now have their own dedicated tab in the side window for improved discoverability.
- Tinted Liquid Glass accessibility toggle for iOS 26 simulators, allowing developers to switch the glass legibility setting live without navigating Settings.app.
- Network requests context menu now includes a "Copy Summary" option that copies a redacted version of the request summary with sensitive data (API keys, bearer tokens, etc.) automatically redacted.
- VoiceOver Accessibility Overlay with keyboard navigation for the Simulator.
- 120 FPS recording support using the Simulator framebuffer (Pro).
- Redesigned main window with Build Insights and Network Insights.
- "Open GitHub Issues" option in the status bar menu.
- Shared Xcode scheme RocketSim Sparkle for Debug-Sparkle and Release-Sparkle (direct distribution) builds.

**Fixed:**

- Added support for latest Simulators.
- Fixed video conversion failing with "Conversion failed, Retry" when recording with an external microphone selected. (Thanks, O. Atkinson!)
- Fixed the network monitor showing requests from old sessions instead of the current session.
- Fixed floating side window not following the Simulator when moving it to a secondary screen in multi-monitor setups. (Thanks, F. Mignogna)
- App Store Connect screenshot dimensions are now exported at the correct native device resolution for all device classes. (Thanks, M. Pękala, T. Sempf!)
- Audio in recorded simulator videos is now properly synchronized with video. (Thanks, Matthew, Avi!)
- Eliminated blank frames at the start of framebuffer recordings caused by decoder warmup.
- Touch indicators in framebuffer recordings now match the appearance of simctl recordings (border ring gap, press-scale animation).
- Location picker popover now correctly enforces dark mode. (Thanks, A. Durbalo)
- User Defaults Editor no longer shows up again after closing and focusing the Simulator. (Thanks, O. Foggin)
- User Defaults Editor now remains open and updates correctly on rebuilds (Thanks, Tito)
- Fixed a crash caused by background preference updates triggering main-actor UI observers off the main executor.
- Side window now correctly updates when switching between same-name simulators with different OS versions.

# 14.5.0 (295)

**New:**

- Side window shows a clear icon now for the Network Monitoring quick view.
- You can now configure metadata to show on top of captures. See the new metadata toggle in the side window.
- The Network Monitor console allows you to export network requests for AI evaluation, including predefined prompts.
- Network requests in the Network Monitor console can now be navigated using arrow keys (up/down) when a cell is selected.

**Improved:**

- Monitoring system settings like dark mode is now more efficient.

**Fixed:**

- Simulator Camera dropdown no longer appears empty
- Preview popover now scales to the available screen with padding so captures always fit.
- Builds created by Xcode 26.2 are now properly monitored.
- Optimized the performance of monitoring new builds and prevented duplicate parsing of build logs.
- Settings sidebar can no longer collapse.

# 14.4.0 (294)

**New:**

- You can now configure the Network Monitor to automatically start a new session when a new build launches. (Thanks, D. Neykov!)
- You can now record the system microphone during video recordings. (Thanks, E. Sanchez, J. Blasius, R. Jonson)

**Improved:**

- RocketSim Connect logs are now using os_log (Thanks, E. Sanchez!)
- Network Monitoring is now much more reliable on reconnecting after relaunches. (Thanks, J. Genden, A. Mittaz, Alex, A. Ashraf)

# 14.3.3 (293)

**Fixed:**

- Start trial side window no longer shows up if already pro or while having a license.
- A crash happening on launch related to app icon fetching (Thanks, Peter V.!)

# 14.3.2 (292)

**New:**

- You can now configure whether duplicate frames in GIFs should be removed to reduce GIF size. (Thanks, Alonzi!)

**Fixed:**

- Better support for fullscreen development.
- 100% loss mode could sometimes affect other Mac applications. This is no longer the case. (Thanks, D. Dimitrov)
- "Watch demo" button is no longer visible when Network Monitor is connected.

# 14.3.1 (291)

**New:**
You can now use CMD to "Save as..." on a thumbnail for a recording.

**Fixed:**

- iPhone 17 real device bezel now works properly
- Added support for M5 simulators (Thanks, L. Creative, vdhamer)
- Added support for latest Apple Watch devices.
- App Icon works again if an app only comes with an Icon Composer app icon.

# 14.3.0 (290)

**New:**

- Push Notifications can now be granted, revoked, or reset. (Thanks for the push, Soundcloud team!)
- Real device bezels are now an option for captures (Thanks for the push, Mustafa & Hidde!)
- "Remove Watermark" option is no longer visible when Pro. (Thanks, Edward!)

**Improved:**

- Floating thumbnail now has a trash icon instead of cross to clearly indicate it's being removed.

# 14.2.5

**New:**

- The floating window can be hidden from the status bar.

**Improved:**

- Network Monitoring setup is more prominent and clearly explained.

**Fixed:**

- Network Speed Control info popup looks good in light mode now (Thanks, A. Puchta!)
- Distances will hide when rulers are turned off (Thanks, Roman!)
- Simulator camera no longer crashes for isStillimageStabilizationScene (Thanks, J. Judelson!)
- The welcome view no longer shows up consistently on launch for free users

# 14.2.4

**Fixed:**

- Magnifier fails when moving to another display (Thanks, S. Lee!)
- Captured photo's using Simulator Camera now contain metadata (Thanks, F. Byaruhanga)
- Roadmap view now looks good in light mode (Thanks, D. Vlasov)
- Custom Simulator names are now properly recorded (Thanks, M. Sabaris)

# 14.2.3 (286)

** Fixed:**

- Cancelling trimming now restores the thumbnail state properly (Thanks, E. Sanchez!)
- Catching failures in recording with enhanced logging to better fix potential issues.
- Touches show up again when exporting for quality (Thanks, Tim!)
- Improved performance, quality, and stability of magnifier

# 14.2.2

**Fixed:**

- Dropping a file in the comparison view no longer crashes (Thanks, V. Rutberg!)
- Crash happening in Simulator Camera when fetching cgImage representation (Thanks, F. Byaruhanga)
- Crash happening in Simulator Camera when configuring `activeColorSpace`
- Network Monitor is now limited to 1000 requests to prevent memory from slowly growing (Thanks, D. Stoyanov)

# 14.2.1 (283)

**Fixed:**

- App Store Connect optimization is not enabled by default anymore
- Light mode appearance for popovers does no longer look wrong (Thanks, cldrr!)
- Xcode build duration formatting respects locale and formats as seconds (Thanks, Omar!)

# 14.2.0

**New:**
You can now generate screenshots and videos in a preferred aspect ratio like 16:9. You'll find this option in the captures side window section. Enjoy!

**Fixed:**

- Pasting images for comparison is now more reliable.
- Enhanced debugging options for myself to help you with Network Speed Control issues. If it's not working, reach out via Settings -> About -> Report an issue.
- The latest Tahoe beta caused the onboarding to crash, this is now solved.

# 14.1.0

**New:**
We enhanced the captures side window. You can now change the touches and background from within the side window and NEW: use a mesh gradient as a background!

**Fixed:**

- RocketSim can now be used together with Pulse integrations.
- App Store Connect resolutions are up to date for September 2025 changes.
- A crash could happen when selecting a file in the design comparison.

# 14.0.1 (278)

**New:**

- The Accessibility Dynamic Type slider now provides quick access to the SwiftUI DynamicType value (Thanks, Leo!)

**Improved:**

- Magnifier shows image in higher quality now (Thanks, M. Lomtev)

**Fixed:**

- NSMicrophoneUsageDescription is no longer required for Simulator Camera (Thanks, P. Friese)
- When recording with a Pro and non-Pro Simulator, the correct one is now always used. (Thanks, L. Goldner)
- Camera only starts streaming when the Simulator actually requested it.
- RocketSimConnect no longer runs when in SwiftUI Previews mode. (Thanks, K. Türk)
- Deeplinks now properly open without blocking the app. (Thanks, N. Mouthaan!)

# 14.0.0 (277)

**New:**

- You can now press spacebar to show a preview of the screenshot/video thumbnail (Thanks, Aayush!)
- App Icon for macOS Tahoe
- Redesign following macOS glassifying effect
- Simplified controls using standard components for easier understanding
- Accent color support, customize to your system preference
- Added support for September 2025 Simulators (17, 17 Pro, 17 Pro Max, Air)

**Improved:**

- Screenshots and videos performance drastically improved
- GIF Conversion performance improved

**Fixed:**

- Magnifier no longer shows the cursor (Thanks, E. Conty!)
- Scrolling of thumbnails with the scroll wheel works more reliable
- A crash happening during GIF conversion should no longer occure

# 13.5.1 (273)

**NEW:**

- The Camera Simulation window can be set to hidden from General Preferences if not needed. (Thanks, M. Elagha)

**FIXED:**

- Applied several performance improvements.
- Audio is no longer out of sync with video (which previously occurred occasionally). (Thanks, M. Elagha)
- The directory picker sometimes stopped working. (Thanks, W. Lutz)
- Simulator Camera now captures metadata even without AVCaptureVideoDataOutput configured. (Thanks, N. Mauri)
- Simulator Camera now works properly with photo and video output. (Thanks, J. Hrach!)
- RocketSim Connect no longer disconnects right after connecting (happened occasionally)
- Simulator Camera now works with DataScannerViewController (Thanks, J. Stoppenbach!)

# 13.5.0 (272)

**NEW:**
Camera Simulation is now generally available and allows you to use your Mac camera inside the Simulator.
With this update, it also support AVCaptureMetadata to detect barcodes like QR.

# 13.4.1 (271)

**NEW:**
You can now use camera functionality in the Simulator by streaming your macOS camera.
Enable this functionality from the Settings and find out more about it in our documentation.

**FIXED:**

- A crash on launch happening due to missing Sparkle framework.
- Adjusting the video zoom factor for camera simulation does no longer result in a crash (no-op).
- Adjusting video mirroring for camera simulation does no longer result in a crash (no-op).
- Camera Simulation is now mirrored by default for a more natural experience. (Thanks, Hidde!)

# 13.4.0 (270)

**NEW:**
You can now use camera functionality in the Simulator by streaming your macOS camera.
Enable this functionality from the Settings and find out more about it in our documentation.

**FIXED:**

- Adjusting the video zoom factor for camera simulation does no longer result in a crash (no-op).
- Adjusting video mirroring for camera simulation does no longer result in a crash (no-op).
- Camera Simulation is now mirrored by default for a more natural experience (Thanks, Hidde!)

# 13.3.4 (268)

**FIXED:**

- Pasteboard URL execution now properly works with the history (Thanks, W. Jacobs!)
- RocketSim Connect no longer shows a warning like 'writeImageAtIndex'. (Thanks, G. Steffens)

# 13.3.3 (267)

**NEW:**

- Clipboard URL will only be replaced by a new URL (Thanks, Monday Team!)
- A clipboard URL history shows up in the status bar menu (Thanks, Monday Team!)

**FIXED:**

- Fixed a crash occuring for builds syncing.
- Fixed a bunch of smaller performance issues.

# 13.3.2 (266)

**FIXED:**

- Side window now works again with latest iPad simulators. (Thanks, R. Groot!)
- Optimized the performance of recent build monitoring which caused high CPU usage.
- Welcome view will be shown less often.

**NEW:**

- You can now disable the welcome view from showing on app startup inside General Settings (Thanks, N. Ansel!)
- You can now disable the orange dot in the status bar from General Settings (Thanks, A. Hershberger!)

# 13.3.1

**FIXED:**

- Recent builds properly update when a Simulator does not have any recent builds yet.
- Deeplinks are handled properly on fresh launch
- Synced app groups JSON files retain order of keys to prevent unexpected Git changes (Thanks, A. Yurkevich!)
- Added support for latest new iPad Simulators

# 13.3.0

**NEW:**

- Build insights now show incremental and clean builds seperately
- You can open deeplinks in the active simulator using a deeplink: rocketsim://open-deeplink?url=<your_url>

**FIXED:**

- Clean builds are no longer counted as a build. This drastically impacted build stats and lowered the averages quite a bit. It's recommended to look at future build stats only after installing this build.

# 13.2.0

**FIXED:**

- Network Monitor works again on macOS 15.4.
- There's now a "Scroll to Bottom" button in the Network Monitor to quickly jump to the latest request.
- By default, the Network Monitor will now follow your latest requests.
- Deleting a lot of Network Monitor requests will no longer result in a crash (Thanks, M. Jönsson)
- RocketSim Connect no longer crashes for background AVAsset download tasks (Thanks, B. Fischer)
- Added extra console logs to clarify if RocketSim Connect is working as expected.
- Fixed a crash happening right on launch (Thanks, C. Swapp)

# 13.1.3

**IMPROVED:**

- Added logging for RocketSimConnect to better facilitate fixing edge cases.

**FIXED:**

- Solved an issue where RocketSimConnect would not work due to invalid state.

# 13.1.2

**FIXED:**

- Found another case in which build insights wouldn't properly sync.

# 13.1.1

**FIXED:**

- Build insights better sync now using registered workspaces.

# 13.1.0

**NEW:**

- You can now use custom coordinates for locations (Thanks, C. Snyder!)
- You can now configure custom names for locations (Thanks, J. Sherlock!)

**FIXED:**

- Application folders open correctly if there are multiple recent builds with the same bundle identifier (Thanks, D. Yoo!)
- Use a fallback locale identifier if locale pretty strings aren't available (Thanks, L. Vogt!)
- Tap area of minus delete button in app actions group is now bigger

# 13.0.7

**NEW:**

- Added support for the iPhone 16e Simulator
- Added support for the iPad Mini (A17 Pro) Simulator
- Added support for new Xcode 16.3 Simulator directories restructure (Thanks, Noam!)

# 13.0.6

**FIXED:**

- Directory opener uses the selected recent build properly. (Thanks, Alonzi)
- Network Speed Control now considers all recent build bundle identifiers for filtering. (Thanks, M. Smith)
- Support more timezones by using known timezone identifiers (Thanks, N. Antebi)

# 13.0.5

**FIXED:**

- An unlinked device is no longer automatically linked upon startup (Thanks, N. Nijland!)
- Build activities are now also synced when already registered, but without App Group (Thanks, Monday team!)

# 13.0.4

Some users experienced issues with the Network Monitor. This can be solved by enabling RocketSim at:
System Settings → Privacy → Local Network → Turn RocketSim on.

We're now actively promoting this in the console as well when RocketSim Connect fails.

# 13.0.3

You're a developer, so you'll recognize this pain: High CPU was caused by an SF Symbol animation in SwiftUI.
Yes, indeed, a single SwiftUI modifier! Fixed now!

**FIXED:**

- Promo offer for monthly now correctly works. (Thanks, J. Fabisevich)
- High CPU caused by Network Monitor symbol animation. (Thanks, J. Fabisevich)
- Network Monitor performance improved for large number of requests (Thanks, K. van Seventer, Corné)
- Email subscribe window no longer jumps between textfields on typing. (Thanks, ayumakesit)

# 13.0.2

**FIXED:**

- RocketSim windows are no longer taking over spaces overview in Mission Control.
- Trial reminder does not automatically subscribe to SwiftLee Weekly.
- Trial copy in paywall only shows if actually eligible.
- Added a deeplink to open the roadmap for voting.

# 13.0.1

**FIXED:**

- Recent build app actions would not always show up.
- Onboarding would close without completing permissions.

# 13.0.0

**NEW:**
sk affecting your Mac's connectivity.

- Onboarding checklist: Try out all RocketSim features by following a features checklist.

**Improved:**

- Stage Manager caused the windows to show up weirdly if minimized.
- Prevent tracking accessibility toggle when source of change is the Simulator.
- Network monitor for free users now properly shows a title bar.
- Dark mode for the Network Monitor (Thanks, Sean!)
- Both left and right shift now work with ruler distance and magnifier (Thanks, SwiftDev on X!)

# 12.12.0

**New:**

- Made it more clear that Network Traffic Monitoring is a thing in RocketSim
- Added RocketSim Connect instructions to set it up using a breakpoint.

**Improved:**

- Simulator Side Window, User Defaults Editor, and Network Traffic window now show up front whenever you open the Simulator. This results in a more seamless development experience.
- Network Traffic Monitor console won't switch back to setup screen after being connected once. This allows you to pause the debugger or continue exploring network requests after a build stopped. (Thanks Abe, Jim, P. Wolowicz)
- Simulator Airplane Mode instructions for Sequoia now deeplinks into the correct system settings window.

**Fixed:**

- Simulator Side Window will show up again when activating the Simulator and it will no longer show a dock icon.
- Captures now require users to manually select a destination the first time, ensuring greater security and explicit consent.

# 12.11.17

- FIXED: An issue causing RocketSim windows to show up in expose on fresh launch (Thanks, J. Fabisevich)
- FIXED: Side window no longer floats on top of other RocketSim windows (Thanks, H. Vukovic)
- FIXED: Welcome screen looks good in light mode (Thanks, Sean)

# 12.11.16

- NEW: User Defaults Editor shows highlighted rows when clicking (Thanks, J. Bryson)
- NEW: Added a welcome view that shows at most once per week or when there's a new major release.
- FIXED: Crash taking place on launching RocketSim to the foreground
- FIXED: Reduced logging causing high CPU in exceptional occasions
- FIXED: RocketSim Connect no longer creates user defaults values

# 12.11.15

- NEW: Preparing for RocketSim Insights

# 12.11.14

- FIXED: An issue causing RocketSim windows to show up in expose (Thanks, J. Fabisevich, P. Friese)
- FIXED: Watermark is now disabled automatically after becoming Pro (Thanks, xu-chris)
- FIXED: Locales are now ordered alphabetically (Thanks, B. Kolkman, Lindboe)

# 12.11.13

- FIXED: another bug caused by Sequoia, leading to developer directory permissions failure. (Thanks, J. McCance)
- UPDATED: Improved the onboarding messaging based on RocktSim Developer Research 2024. Developers report building up to 2 times faster.
- NEW: You can now redeem offer codes from the sales view.

# 12.11.12

- FIXED: macOS 15.1 will fix Xcode access on Sequoia. Until then, this release contains a fix to solve Xcode selection for the current active session.

# 12.11.11

- FIXED: App icon no longer shows up if there's no RocketSim window visible (Thanks, J. Fabisevich, K. Oelfke)

# 12.11.10

- NEW: Added notes about a bug on macOS 15.0.0 causing Xcode selection to fail unexpectedly.

# 12.11.9

- FIXED: A crash happening when changing the grid size to 0 while grid is visible (Thanks, Miguelife)
- FIXED: Latest devices support for App Store Connect preview resolutions
- FIXED: Side window remains clickable when preferences are open (Thanks, J. Bailey)
- FIXED: Adding new deeplinks, push notifications, or locations refreshes the side window (Thanks, Tomas)
- FIXED: Wildcard bundle identifiers now work with push notifications
- FIXED: Deeplinks, Locations, and Push Notifications no longer require two clicks when RocketSim is not in focus (Thanks, J. Bailey)
- FIXED: RocketSim no longer occupies screen sharing (Thanks, J. Fabisevich)
- FIXED: Xcode selection is no longer needed for newest Watch Simulator (Thanks, K. Oelfke)
- NEW: Saved location will be opened if thumbnails auto close settings is enabled (Thanks, F. Cani)
- NEW: App Actions preferences screen is now using a table for easier editing, filtering, and handling large number of actions.

# 12.11.8

- FIXED: A crash happening on launch for some users. (Thanks, D. Taka, L. Gergel)

# 12.11.7

- NEW: Added support for iPhone 16 etc. devices

# 12.11.6

## Internal

- Migrated to use ConvertKit emails

# 12.11.5

- FIXED: RocketSim's full screen window is no longer visible during screen sharing (Thanks, J. Fabisevich!)
- FIXED: Network Monitor toolbar no longer disappears or becomes unresponive

# 12.11.4

- NEW: Updated the onboarding and added feature previews to sales page.
- FIXED: A crash happening for some clients due to CA_ASSERT_MAIN_THREAD_TRANSACTIONS (Thanks, J. Riley!)
- FIXED: A crash happening when turning on/off slow animations

# 12.11.3

- NEW: Side window shows last 5 network requests
- FIXED: RocketSim Connect onboarding allows scrolling

# 12.11.2

- NEW: Network Monitor UI improvements, including help text & hiding unuseful elements (Thanks, E. Sanchez!)
- NEW: RocketSim Connect onboarding shows code examples (Thanks, E. Sanchez!)
- FIXED: RocketSim launches faster now due to optimizations
- FIXED: You can no longer open multiple RocketSim Connect setup windows

# 12.11.1

- FIXED: Grammar mistake in RocketSim Connect setup code
- FIXED: Removed assertion failures in Connect code and replaced with logs

# 12.11.0

- NEW: RocketSim Connect with Network Monitoring
- FIXED: Landscape left- or right will now be correctly detected.

# 12.10.0

- NEW: Copy pasteboard from and to the Simulator (Thanks, Basel)
- NEW: Toggle slow animations from the comparing window
- NEW: Toggle slow animations using a shortcut
- FIXED: RocketSim's windows are no longer hidden during screen capture
- FIXED: Ruler distances don't show up anymore if rulers are hidden
- IMPROVED: Application launch performance
- IMPROVED: Onboarding no longer asks for email since there's an in-app option

### Internal

- IMPROVED: Removed unnecessary refresh of devices on launch
- UPDATED: No longer using legacy RevenueCat API Key

# 12.9.5

- NEW: Application Groups can now be defined using wildcards. E.g. com.company.\* (Thanks, George Labs!)
- FIXED: Status bar update minimum Xcode version now shows currently configured Xcode version (Thanks, Owen!)
- FIXED: Build statistics wouldn't always update in real time

# 12.9.4

- FIXED: Side window is no longet cut off (Thanks, D. Vekariya)

# 12.9.3

- NEW: Add support for latest iPad M4 Simulator

# 12.9.2

- NEW: Explore build durations per Xcode version
- NEW: App Icon is now aligned with Xcode & Simulator app icons (Thanks, E. Sanchez)

### Internal

- NEW: Added email upsell in side window
- NEW: Added promo offer upsell in side window
- NEW: Added `Campaign` custom field to Sendy subscriptions

# 12.9.1

- NEW: Build insights show a p75 and p95 percentile for better understanding of build times
- FIXED: Build insights change arrow is now correct
- FIXED: Apple TV is still unsupported, but no longer becomes unrecoverable.
- FIXED: Order of App Actions in preferences now matches the order of the side window (Thanks, J. Fabisevich)
- FIXED: Vision Pro screenshots are no longer skewed (Thanks, R. Lariotte)
- FIXED: App Preview Videos are now correctly optimized for App Store Connect (Thanks, A. Sereno, O. Bukhantsov)
- FIXED: URLs executed from clipboard are now properly encoded (Thanks, W. Jacobs)

# 12.9.0

- NEW: Build insights. Track your build count and duration from within the side window
- IMPROVED: Perform button contains a chevron now to improve the affordance (Thanks, E. Sanchez)
- FIXED: Device names with e.g. 16GB in their name now work with the side window (Thanks, J. van Order)
- FIXED: Status bar correctly shows 9:41 in all timezones now (Thanks, P. Friese)
- FIXED: RocketSim's windows don't show up as sharable during meetings anymore (Thanks, R. Verhoeven)
- FIXED: Recent builds are now filtered on Simulator runtime identifier

# 12.8.0

- NEW: Other plist files found inside the standard preferences folder are now available for the User Defaults Editor (Thanks, M. De Vries)
- IMPROVED: Adding a new action now responds to the return key (Thanks, J. Fabisevich)
- IMPROVED: Deeplinks edit view now shows a bigger textfield for easier URL editing (Thanks, M. Buchetics)
- IMPROVED: OS version prefix will now show up if two builds with the same name and simulator show up to distinguish builds (Thanks, M. Monizza)
- FIXED: Changing the status bar wifi bars from 4 to 2 and back to 4 now works (Thanks, R. Lariotte)
- FIXED: Editing a location now works again (Thanks, M. Buchetics)

# 12.7.1

- FIXED: Simulator window updates to another Simulator upon closing a Simulator
- FIXED: Vision Pro Simulator no longer asks for Xcode version (Thanks, F. Morin!)

# 12.7.0

- FIXED: Configuring the status bar time when 24 hour clock is turned of now works (Thanks, F. Pizzano!)
- FIXED: The Side Window will now show up next to clones as well. (Thanks, K. Matzka!)
- FIXED: Two Simulators, same name, different OS, are now handled well with the Side Window. (Thanks, R. Silva!)
- FIXED: Watermarks are now correctly positioned on all Simulators
- FIXED: App Store Connect App Preview resolutions are now correct (Thanks, A. Arutiunov, S. Gardner!)
- FIXED: Video timer visible after recording stopped no longer happens. (thanks, R. Silva!)
- IMPROVED: Side window updates faster when switching simulators using single-click
- IMPROVED: Reduced memory footprint and increased performance of switching between Simulators
- IMPROVED: Recent builds refresh much faster due to caching, resulting in a more responsive status bar menu (Thanks, M. Renaud!)

### Internal

- FIXED: Added a source field for SwiftLee subscribers

# 12.6.5

- FIXED: Changing the status bar could result in a crash (Thanks, F. Pizzano!)

### Internal

- NEW: Opt-in all users for launch at login to increase retention.
- NEW: Update segmentation for email subscribers to allow email campaigns for custom segments

# 12.6.4

- FIXED: Sometimes the sales window would show up, even when you're Pro.

### Internal

- NEW: Tracking launch on start as user property
- FIXED: License activation timeout no longer results in pro becoming `false`
- FIXED: Discount strikethrough price now matches the actual normal price when using monthly package

# 12.6.3

- FIXED: Simulators would sometimes not load if one of the Simulators' state is "Creating" (Thanks, R. Wells!)
- FIXED: Watch status bar changes aren't supported and that's now clear from the UI (Thanks, B. Rudhart)
- FIXED: When status bar overrides aren't available, the UI will now tell you

# 12.6.2

- NEW: Onboarding shows recent builds
- FIXED: Status bar time is now set to 9:41 in all timezones (Thanks, G. Jerman)
- FIXED: Recent builds would sometimes not show up right after launch
- FIXED: Added small improvements to the sales view

# 12.6.1

- NEW: Onboarding shows recent builds
- FIXED: Status bar time is now set to 9:41 in all timezones (Thanks, G. Jerman)
- FIXED: Recent builds would sometimes not show up right after launch

# 12.6.0

- NEW: You can now update the status bar appearance from the capturing window.

# 12.5.0

- NEW: You can now adjust comparison offset using the keyboard. Hold shift to move with 10px at each step. (Thanks, C. Riboe, C. Garcia!)
- FIXED: Simulator is not launched on fresh RocketSim launch. (Thanks, G. Jerman!)
- FIXED: Changing the captures location didn't update the UI (Thanks, B. Scott!)

### Internal:

- NEW: Added SwiftLee Weekly to menu subscribe
- NEW: Updated `emailSubscribe` event to contain list as property

# 12.4.2

- FIXED: JSON Syncing of app groups is now more clear
- FIXED: Rulers distance no longer clips behind device mask (Thanks, E. Ntonas!)

### Internal

- NEW: You can now subscribe to SwiftLee Weekly in the onboarding

# 12.4.1

- FIXED: Crash wasn't fixed previously. Now it should be by using CADisplayLink for the magnifier.
- FIXED: Another small crash found when the grid thick lines was set to 0 (Thanks, Arman!)

### Internal

- NEW: Updated tracking event for payramp
- FIXED: Booting Simulator on launch now works as expected

# 12.4.0

- FIXED: A crash happening when the Grid block size was set to 0 (Thanks, Arman!)
- FIXED: A crash related to the magnifier
- FIXED: Onboarding demo video button would not change from 'skip' to 'next' (Thanks, Swaan!)

### Internal

- NEW: Payramp experiment

# 12.3.0

- NEW: Recent builds selection now shows "No other builds" when there's only a single recent build available. (Thanks, B. Scheele)
- NEW: A new reset button allows you to restore dynamic type to its default value (Thanks, H. van der Ploeg)
- NEW: Filenames for screenshots and recordings now contain the device inches (Thanks, J. Bryson)
- NEW: You can now open the recordings destination location from the Settings screen (Thanks, R. Silva)
- NEW: You can now disable the side window damping animation from the Settings (Thanks, devmuaz)
- NEW: Enable auto saving for captures from the Captures settings screens (Thanks, D. Smith)
- NEW: A new shortcut allows you to quickly minimize the side window (Thanks, D. Lutti)
- NEW: Search App Actions to filter a large collection (Thanks, F. Jacques)
- FIXED: Improved performance of SwiftUI redraws to increase overall responsiveness

# 12.2.0

- NEW: Increased the contrast of the side window for better visibility on dark backgrounds
- NEW: Added a 'Report an issue' menu item to the status bar menu (Thanks, O. Bilous)
- NEW: Added a small white border to increase visibility of onboarding window
- FIXED: Lifetime subscription (yes, that existed in the early days!) now correctly restores when other subscriptions are also found (Thanks, P. Adams!)
- FIXED: Updated Xcode selection failed alert (Thanks, O. Bilous)

### Internal

- NEW: Add promo offer for yearly subscription

# 12.1.1

- FIXED: Group User Defaults are now detected if the group identifier doesn't contain the exact bundle identifier (Thanks, H. van der Ploeg)

# 12.1.0

- NEW: Redesigned the recent builds window to be more focused on the current application
- NEW: Any User Defaults plist inside your App Group can now be edited (Thanks, R. Stone)
- NEW: A dedicated User Defaults button makes accessing the User Defaults Editor easier

# 12.0.4

- FIXED: Group User Defaults would not always show up (Thanks, S. Sturm, H. van der Ploeg)
- NEW: Added a Status Bar Menu link to RocketSim's new documentation

# 12.0.3

- FIXED: Recovering from unknown Simulator is now guided by allowing you to select a new Xcode
- FIXED: User Defaults search is now case insensitive (Thanks, K. Oelfke)
- FIXED: Closing all Simulator could result in high CPU usage (Thanks, M. Doubek, K. Oelfke)

# 12.0.2

- FIXED: Welcome screen textfield editing works again (Thanks, J. Parker)
- UPDATED: New support email address

# 12.0.1

- FIXED: Recordings and screenshots work again

# 12.0.0

- NEW: A brand new User Defaults editor allows you to edit user defaults in realtime
- NEW: Added Group User Defaults to the list of files & directories

# 11.3.0

- NEW: Added an onboarding video to both status bar menu and onboarding.
- FIXED: Side window actions are now working directly even when the window is not active.

# 11.2.2

- FIXED: Added support for latest simulators

# 11.2.1

- NEW: You can now position an overlay image using pixel precision (Thanks, C. Garcia, A. Spreys)
- FIXED: Touches only show when enabled. (Thanks, J. Wardell)
- FIXED: Increased contrast of Roadmap view (Thanks, E. Dorphy)
- FIXED: Rulers & Magnifier now work correctly in landscape mode (Thanks, S. Houtzager)
- FIXED: Cursor will no longer be visible inside magnifier (Thanks, A. Dee)
- FIXED: Magnifier vertical coordinates are no longer inverted (Thanks, M. Strokin)

# 11.2.0

- NEW: Perform Menu Action: Relaunch your app in a given language/locale (Thanks, V. Socaciu)
- NEW: Perform Menu Action: Relaunch your app in a given time zone
- FIXED: Touches on visionOS Simulator are now positioned correctly.
- IMPROVED: Roadmap items are now sorted on status

# 11.1.0

- NEW: You can update the time zone with a location change (Thanks, O. Khan!)
- NEW: Mouse events will now clickthrough the comparing overlay image
- FIXED: Comparing tool and rulers work again (Thanks, H. Solorzano)

# 11.0.0

- NEW: Added support for the Apple Vision (visionOS) Simulator
- NEW: Added support for the Apple Watch Simulator
- NEW: Added support for Xcode 15 Beta
- IMPROVED: Bezels look sharper, and inputs are better placed
- IMPROVED: Bezel captures are generating faster
- FIXED: Audio recording works again on macOS 13.3 and up

Beta 2

- NEW: Added extra debug logging for audio issues
- NEW: Added pressing touch animations
- FIXED: Default touches color is now better of contrast

Beta 3:

- NEW: Edge pop drag touches are now visible in recordings (Thanks, Julia)
- NEW: Touches show with a little extra in-animation for easier following
- NEW: A new Capturing Setting allows to show touches constantly, following your mouse. Also known as Attention Effect. (Thanks, Btjones)
- FIXED: Touches now work through the overlay if opacity mode is active (Thanks, Hidde)
- FIXED: Default App Icon for watchOS is now correct (Thanks, Hidde)
- FIXED: watchOS App Icon is now rounded in Recent Builds (Thanks, Hidde)

# 10.5.1

- FIXED: You can vote on features again. Open the Status Bar Menu and select "Roadmap..."

# 10.5.0

- NEW: Added an environment toggle for Light/Dark Mode
- NEW: You can now use ⇧ Shift to show the distance between rulers
- UPDATED: Onboarding now asks for Developer Directory access to ensure functionalities like environment toggles work as expected

# 10.4.1

- FIXED: Sales window only opens once after ruler was clicked (Thanks, Dr. Holger Flick)
- FIXED: Recording audio with an external screen is now working (Thanks, alvesmarcos)

# 10.4.0

- NEW: License managing

NEW SUBTITLE

- Build Apps Faster

* Rulers, Grid, Swift Tools

NEW KEYWORDS

- swift,swiftui,gif,tools,simctl,recording,devcleaner,grid,ruler,productivity,design,touches,bezels

* playground,testflight,swiftui,deeplink,bakery,accessibility,xscope,simctl,recording,devcleaner,build

# 10.3.3

- FIXED: Environment Override Toggles will now work consistently (Thanks, S. Zats, A. Savides, and many more!)
- FIXED: Ruler outputs are no longer cut off (Thanks, V. Yevtushenko, Jostster)

# 10.3.2

- NEW: Implemented a slight under-the-hood improvement and fixed two of the most significant crashes.

# 10.3.1

- FIXED: Recordings could fail when audio was enabled (Thanks, B. Skane)

# 10.3.0

- NEW: Added an onboarding option to follow RocketSim's email list
- NEW: Simulator will launch and open when RocketSim starts (Thanks, Fesh-com)
- NEW: Advanced comparing sliders show pixel value for x- and y offsets. (Thanks, L. Griffie)
- NEW: You can double tap the advanced slider value textfields to reset
- NEW: Magnifier toggling can now be disabled
- NEW: You can use the Magnifier outside of the screen bounds
- NEW: Pick a color using the magnifier and copy the value as NSColor, UIColor, or SwiftUI Color
- FIXED: Simulator Side Window no longer attaches to Simulator NSMenus (Thanks, Vasselli)
- FIXED: Rulers can be removed by dragging outside of the view again

# 10.2.1

- UPDATED: Improved Tab Animation
- NEW: Airplane Mode system extension approval requirement is more clear
- NEW: Simulator automatically opens after onboarding completes

# 10.2.0

- NEW: Environment Overrides for Accessibility & Dynamic Type
- NEW: Moved the minimize button to the more menu
- NEW: Improved contrast of tab view and added some animations

# 10.1.0

- NEW: Airplane mode. Disable networking for a specific Simulator app, without affecting your Mac connectivity.
- NEW: Added a Settings promotion section
- FIXED: Improved touch area of Grid & Rulers buttons (Thanks, D. Cherny)
- FIXED: Permission buttons work again when locations section collapsed (Thanks, R. Jonson)
- FIXED: A crash happening when closing sheets
- FIXED: A crash happening when simulating a route with over 4000 waypoints (Thanks, A. Hart)

# 10.0.6

- NEW: Enable Stage Manager from the Status Bar Menu for the front-most Simulator (has to be an iPad). (Thanks, M. Zelinka)
- FIXED: iPad Air (5th Generation) with App Store Connect Preview conversion enabled now works. (Thanks, P. Miller)
- FIXED: GIFs are now correctly supporting landscape.
- FIXED: Onboarding is no longer a floating panel. (Thanks, J. Wardell)

# 10.0.5

- NEW: Sales View Redesign
- NEW: Onboarding re-activates after granted permissions
- FIXED: Deeplinks in the side window will now consistently execute

# 10.0.4

- UPDATED: Amplitude tracking for screens

# 10.0.3

- NEW DEVELOPER UTILITY: What the Error Code?? Get an explanation for errors like "The operation couldn't be completed"
- UPDATED: App Icon shows and hides based on visible windows

# 10.0.2

- NEW: You'll be warned if you're using multiple groups with the same bundle identifier
- NEW: You can now keep the floating windows visible, even when the Simulator hides. This can be useful when implementing designs with other IDEs like VSCode.
- FIXED: Screenshots no longer result in "Images can't contain alpha channels or transparencies." if dragged into App Store Connect (Thanks, B. Thompson, N. Efergan)
- FIXED: Reset button in side window not working properly (Thanks, D. Giani)
- FIXED: Section Header of quick actions is not tappable
- UPDATED: Changed Quick Actions add button title to just "Add"

# 10.0.1

FIXED

- Floating windows sometimes didn't show (Thanks, R. Jonson)

# 10.0

Introducing Location Simulation

- Scenario testing: City Run, Bicycle run, and Freeway Drive
- Simulate routes from start to destination using Quick Actions
- Update GPS to a specific point on the map

NEW

- Vote for upcoming features using the Roadmap statusbar menu item
- GIFs now support bezels and touches
- Recordings perform significantly faster
- Location Quick Actions: update the location of the Simulator
- Toggle between Quick Actions types for better overview
- Quick Actions show a help popover in case of long titles

FIXED

- Recent builds wouldn't always refresh

# 9.5.0

- NEW: Record videos with audio
- NEW: Grant, revoke, or reset camera permissions
- NEW: Access Settings from the side window menu
- FIXED: Magnifier now works on a second screen
- FIXED: Both screenshot & video now apply the same rotation

# 9.4.0

- NEW: Magnify for precise design validation
- NEW: Access settings from the side window context menu
- FIXED: Added support for the latest Simulators

# 9.3.0:

- NEW: Advanced comparing options. Adjust zoom, horizontal, and vertical offsets.
- FIXED: Renamed Preferences to Settings

# 9.2.0:

- NEW: Added a directory for File Provider Storage (#249)
- NEW: Derived Data deletion is more performant by using trash (#245)
- NEW: Added a Terminate perform action
- NEW: Added a Relaunch perform action (#238)
- FIXED: Side window correctly shows on secondary screens (#256)
- FIXED: Editing App Actions Group title performs more consistently (#251)

# 9.1.0:

- NEW: Minimize mode. Hide the side window when you don't need it
- NEW: Sticky window alignment. Always show the window to the left, bottom, or right
- NEW: Added animations to improve the experience
- NEW: Screenshots now support App Store Connect Optimization
- NEW: Videos & Screenshots with bezels now support App Store Connect Optimization
- NEW: The Side Window animates smoothly with your Simulator

# 9.0.2

- FIXED: A minor issue causing in-app purchases to fail

# 9.0.1

- FIXED: Rulers are now clipped to the bounds of the Simulator screen
- FIXED: Update menu bar icon adjusts correctly and shows black in light mode

# 9.0.0

- NEW: Bundle identifier-based App Actions
- NEW: Send Push Notifications
- NEW: Updated floating window design
- NEW: Grant, Revoke, and Reset permissions quickly
- NEW: Videos support alpha channels now
- FIXED: Added support for the latest devices (Simulators)
- FIXED: App crashing with a grid block size of 0

# 8.7.0

- Bezels work again for free users
- Increased performance across the app, making the app feel more performant

# 8.6.2

- "An update is available" message no longer shows when you're already on the latest version.

# 8.6.1

- Applied several minor performance improvements and enhanced support logs

# 8.6.0

- Added support for the latest announced devices and new Simulators
- Fixed an issue causing RocketSim to be stuck at launch

# 8.5.0

NEW

- You can now change the device bezel color to any color you like

FIXES

- Fixed a typo (Thanks, vdhamer!)
- Sales window symbol is no longer wrongly displayed (Thanks, AbdelAli!)

# 8.4.0

- Recent builds window visibility can be toggled from preferences
- Recent builds with Single App Icon are now displayed correctly (Thanks, Sherlouk!)

# 8.3.0

NEW

- Grids now support thin & thick lines, configurable from the preferences.

# 8.2.0

NEW

- Rulers now show percentage for better position control. (Thanks for the idea, Hidde!)
- Derived data and previews cache deletion confirm alerts can now be suppressed. (Thanks for the idea, Sindre!)
  FIXES
- Confirmation alerts are now following the Human Interface Guidelines. (Thanks, Sindre!)

# 8.1.0

NEW

- Delete the Xcode Previews Cache in case you're running into Previews issues. (Thanks for the tip, Terje!)

# 8.0.3

FIXES

- Rating request popups is no longer spammy, sorry! (Thanks, Raph!)
- RocketSim window no longer shows up during space switching (Thanks, Nathan!)

# 8.0.2

FIXES

- Sales view is now better aligned (Thanks, F. Wallner!)
- Applied several performance improvements

# 8.0.1

NEW

- A new App Icon as a result of a collaboration with Michael Flarup and Adam Whitcroft.
- Added support for switching scenes

FIXES

- Statusbar image is now a little less wide (Thanks, Flo!)
- Removed Derived Data deletion confirmation (Thanks, J. Blasius!)
- Improve support for external screens
- Floating thumbnails buttons now always work (Thanks, R. Skov!)

# 8.0.0

NEW

- Introducing Grids & Rulers
- Derived Data can now be deleted globally or per app
- Added a deeplink group remove button
- Floating windows visibility can now be toggled from the status bar menu
- You can now configure a shortcut to toggle the visibility of the floating windows

FIXES

- Copy of asset now actually copies the file
- Recent build menu now opens correctly on a second screen
- Touch no longer appears in the bottom-left corner
- Floating action buttons now also appear after the conversion completes while hovering
- The first touch is now captured as well during recordings
- Floating thumbnails start a little higher to take into account the dock spacing
- Onboarding images are no longer blurry on non-retina displays

# 0.5.0

- Pasteboard URL is now correctly remembered
- Pasteboard URL is now limited to 30 characters

# 0.4.0

- Refresh removed from the menu. Refreshing now happens automatically
- App version number is now visible in the preferences screen
- Running a deeplink successfully no longer shows an error notification
- Failures are reported more clearly with describing alerts
- Added simple tracking using Google Analytics

# 0.3.0

- You can now run a deeplink from the clipboard (#24)
- It's now more clear that the JSON feed URL should be a remote URL (#19)

# 0.2.0

- Showing a notification if deeplink launching failed (#20)
- Bring the simulator to the front upon executing the deeplink
- Use a shortcut to relaunch the last deeplink
- Using the front-most simulator now for deeplinking
- Releases can now be delivered (#13)
- No longer show error for successful deeplink

# 0.1.0

- Initial release containing a JSON feed and `.plist` file option
