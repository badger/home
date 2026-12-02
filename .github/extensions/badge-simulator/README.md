# Badge Simulator canvas

A [GitHub Copilot app](https://docs.github.com/copilot) canvas that runs a
Universe 2026 app from `badge/apps/<app>` on the 3D badge simulator from
[badger.github.io](https://badger.github.io). It is a project extension,
discovered when a supported Copilot desktop app opens a session in this
repository with project extensions enabled and any required trust approved.
Cloning the repository alone does not prove the extension loaded.

- **Live reload**: the canvas watches `badge/apps/<app>` and reruns the app
  whenever a file changes, so it always shows the latest code.
- **Badge controls**: zoom (+/−), **Screen**/**Full** views (starts in
  Full) and **Rotate** to turn the badge upside down. You can click the 3D
  buttons, use the on-screen keys, or use the keyboard (arrows, Space/Enter =
  Select, Esc = Home, WASD/J/K/U for the gamepad).
- **Deploy**: asks Copilot to install the selected app on a badge connected
  over USB. It always uses USB mass-storage mode (entered over serial, so no
  button presses are needed) and follows "Installing an app" in
  [`hardware/USB_SERIAL.md`](../../../hardware/USB_SERIAL.md), including
  copying the patched menu `app.py` if the badge's menu doesn't show app
  `icon.png` files yet, plus [`badge/AGENTS.md`](../../../badge/AGENTS.md).
  It finishes by rebooting the badge so it leaves mass-storage, REPL and test
  modes and returns to the menu.
- **Theme**: follows the Copilot app's light or dark theme.
- **HOME** runs the app's `on_exit` and restarts it, because there is no menu.
- **Output** shows `print()` output and tracebacks from MicroPython.

## Using it

Ask Copilot to "open the Badge Simulator for flappy_mona", or have the agent
call `open_canvas` with `canvasId: "badge-simulator"` and
`instanceId: "badge-preview"`, plus
`input: { "app": "<folder under badge/apps>" }`. First call
`list_canvas_capabilities` with `canvasId: "badge-simulator"` to read the
supported inputs. Use the same `instanceId: "badge-preview"` in every
`invoke_canvas_action` call. You can also choose an app from the drop-down.

This is the dedicated **Badge Simulator** canvas, not `browser`.
`open_canvas` returns a local HTTP URL because the extension serves its own
page. That is normal. Do not start a second server or open the returned URL in
a Browser canvas as a substitute.

The repository's Copilot instructions make the simulator the default: when
you ask Copilot to build, run or deploy an app, it opens the app here first,
checks it, and reminds you to press **Deploy** when you're ready to install it
on your badge.

The agent can drive the canvas with `invoke_canvas_action`:

| Action | Input | Purpose |
| --- | --- | --- |
| `load_app` | `{ "app": "snake" }` | Switch to another app |
| `reload` | `{ "restart_runtime"?: true }` | Rerun now (normally automatic) |
| `get_output` | `{ "lines"?: 80, "since"?: cursor }` | Status (running, crashed, fps, frames, resolution, orientation, backlight), recent output and the last error mapped to `badge/apps/...:line` |
| `press` | `{ "button": "select", "duration_ms"?: 120 }` | Press `up`, `down`, `left`, `right`, `select`, `home`, `back`, `menu` (or `a`/`b`/`c`); combine with `"a+b"` |
| `screenshot` | `{ "label"?: "title" }` | Save the badge screen as a PNG and return its path |
| `record` | `{ "duration_ms"?: 3000, "fps"?: 15, "steps"?: [...], "restart"?: true, "video"?: true, "save_frames"?: true }` | Record the screen while optional `run_script` steps run. Writes an animated GIF, a labelled contact-sheet PNG of evenly spaced frames, and optionally MP4/WebM video and per-frame PNGs. Returns their paths, `distinct_frames` and `longest_static_ms` |
| `exec` | `{ "code": "score", "timeout_ms"?: 5000 }` | Run MicroPython in the running app's globals (a REPL); expressions return their repr |
| `wait_for` | `{ "pattern"?: "regex", "frames"?: 30, "until_crash"?: true, "timeout_ms"?: 5000, "since"?: cursor }` | Wait for output, rendered frames or a crash instead of sleeping |
| `run_script` | `{ "steps": [...], "restart"?: true }` | Scripted test: `press`, `wait_ms`, `screenshot`, `exec`, `wait_for` and `rotate` steps, stopping on a crash |
| `rotate` | `{ "upside_down"?: true }` | Turn the badge upside down (or toggle) |
| `check_app` | `{ "app"?: "snake" }` | Pre-flight checks: `__init__.py`, 24x24 `icon.png`, README rules from CI, 2025 API usage and committed secrets |

A good debugging loop is `check_app`, then `run_script` (or `wait_for`) to
exercise the app, then `error.location` from the result to find the failing
line, fix it, and repeat; the canvas reloads on save. To check motion or
animation, `record` the interaction and view the contact sheet; the GIF or
video is ready to attach to a pull request. Keep the canvas visible
while testing: a hidden panel pauses the simulator.

Only one `record` action can run per canvas at a time, including its optional
restart and export. An explicit `scale` must be an integer from 1 to 4.
Capture waits for a real app frame rather than recording the initial placeholder,
includes the latest screen when stopped, and excludes export time from its
reported capture duration and GIF timing.

The simulator approximates the badge firmware, so test on real hardware before
you open a pull request.

## Setup on another Mac and load failures

Open a project session in the full `badger/home` checkout, not just a folder
containing a copy of the skill. Keep this entire extension folder, including
`media.mjs`, `web/` and `src/`. Installing `hyb26-skill` alone does not install
the canvas extension. No separate SDK install or simulator build is needed
to use the committed extension.

If the agent says the canvas is unavailable:

1. Discover `extensions_manage` if deferred and call `operation: "list"`.
   Look for `project:badge-simulator`; do not infer availability from the
   files alone.
2. For a failed extension, call
   `operation: "inspect", name: "project:badge-simulator"` and read its error
   and log. Fix the reported cause, not a guessed one.
3. For a missing extension, confirm the session checkout contains
   `.github/extensions/badge-simulator/extension.mjs`. Resolve any repository
   trust or extension enablement prompt in the app. The agent cannot approve
   trust for the user.
4. After updating the checkout or fixing a load error, call
   `extensions_reload`, then list again. If it loaded, call
   `list_canvas_capabilities` and open the dedicated canvas as above.
5. If it still fails, record the affected desktop app version with
   `get_app_info` on that Mac, the extension status, and the error from
   `inspect`. A version reported by a different Mac is not evidence.

Do not run `node extension.mjs` as a startup test: the Copilot host supplies
the SDK and session connection. Do not copy the extension into the user's
extensions folder as a repair; project and user copies can both load and make
the canvas ID ambiguous. If both already exist, inspect their full IDs and
pass the intended `extensionId` to canvas discovery/open calls.

If the extension loaded but its panel fails, use `get_output` to separate a
runtime download failure, paused panel, or Python app error from a load error.
The first run needs access to the pinned files on `raw.githubusercontent.com`;
later runs use the cache described below. Report the actual failure before
offering the website as an alternative. A Browser canvas workaround does not
prove the dedicated extension works.

## How it works

`extension.mjs` starts a loopback HTTP server for each canvas. The server
hosts `web/`, sends the app's files to the page, and pushes reload events when
they change. The page (`web/simulator.js`) runs the badge's MicroPython WASM
runtime in a web worker and draws frames on the 3D model. Recordings stream
changed frames from the page to the extension, and `media.mjs` encodes the GIF
and PNGs without dependencies. Video comes from the browser's `MediaRecorder`.
Screenshots and recordings are written to the session's
`files/badge-simulator/` folder.

The runtime (about 6 MB: WASM, simulator filesystem and badge model) is
downloaded from the badger.github.io revision in `web/BUILD_INFO.json` the
first time you open the canvas. It is cached in
`~/.copilot/cache/badge-simulator/<revision>/` (or under `$COPILOT_HOME`), so
the canvas works offline after that.

## Updating the simulator

`web/simulator.js` is generated. Edit `src/entry.ts`, `web/index.html` or
`web/simulator.css`, then rebuild against the site's simulator modules:

```bash
node .github/extensions/badge-simulator/build.mjs            # latest main
node .github/extensions/badge-simulator/build.mjs --ref <sha> # specific revision
```

The script clones `badger/badger.github.io`, installs its dependencies, bundles
`src/entry.ts` with esbuild and records the revision in `web/BUILD_INFO.json`,
which also selects the matching runtime. Pass `--site <checkout>` to reuse a
local clone. Reload extensions in Copilot (or restart the app) to pick up
changes to `extension.mjs`.

Run the dependency-free recording regression tests with Node.js 24 or newer:

```powershell
node --test .github\extensions\badge-simulator\recording.test.mjs
```
