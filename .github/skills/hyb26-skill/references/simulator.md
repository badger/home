# Badge Simulator and website

`badger/badger.github.io` hosts a browser simulator built on
`pimoroni/badgeware-web-simulator` with MicroPython compiled to WebAssembly.
Use it for layout and logic checks; use a physical badge to verify hardware.

## Dedicated canvas in GitHub Copilot desktop

In a full `badger/home` checkout, prefer the project extension at
`.github/extensions/badge-simulator/`. It provides a dedicated Badge Simulator
panel, automatic reload, agent controls, output, screenshots, and **Deploy**.
It is not the generic Browser canvas.

Call `list_canvas_capabilities` with `canvasId: "badge-simulator"`, then
`open_canvas` with `canvasId: "badge-simulator"`,
`instanceId: "badge-preview"`, and `input: { "app": "flappy_mona" }`.
Use that same `instanceId` in `invoke_canvas_action` for `check_app`,
`wait_for`, `run_script`, `get_output`, and `screenshot`.
Keep the panel visible while testing. Read the extension's README for full
action inputs.

The extension owns its local HTTP server. Its returned
`http://127.0.0.1:<port>/` URL is expected. Do not open a second Browser canvas
or start a replacement server just because the returned URL is local.

## If the dedicated canvas is missing

1. Discover `extensions_manage` if deferred, then call it with
   `operation: "list"`. Look for `project:badge-simulator`.
2. If it failed, call `operation: "inspect", name: "project:badge-simulator"`.
   Read the actual error and log before changing anything.
3. If it is missing, confirm the session uses the full checkout containing
   `.github/extensions/badge-simulator/extension.mjs`. Installing this skill
   alone does not install the canvas. The user must resolve any trust or
   extension enablement prompt in the desktop app.
4. After updating the checkout or fixing the reported problem, call
   `extensions_reload`, list again, inspect the canvas capabilities, and open
   the dedicated panel. Do not assume reload succeeded.
5. If it still fails, report the error, extension status, and the desktop app
   version from the affected Mac (`get_app_info` when available). Do not guess
   an SDK install, simulator rebuild, or duplicate extension as a fix.

Only use the website below when the dedicated canvas is confirmed unavailable
or the user requests it. State why it is unavailable. A working website or
Browser canvas does not verify the extension.

The extension is loaded by the Copilot app, which supplies its SDK. Running
`node extension.mjs` from a shell is not a valid extension startup test.

## Pages

- https://badger.github.io/editor: code editor plus a live 320x240 badge.
  Paste or open an app's `__init__.py` and assets and run it.
- https://badger.github.io/apps: app store and USB disk tools. In a
  Chromium-based browser it can open the mounted BADGER volume (choose the
  folder that contains `apps`) to install, update, or remove apps.
- https://badger.github.io/about-badge: boots the menu in the simulator.

## What it models

- 160x120 and HIRES 320x240 drawing with the 2026 globals and fonts.
- The six main buttons from the keyboard and on-screen controls.
- IMU from device motion on phones, otherwise an upright badge.
- Wi-Fi always "connected"; HTTP through browser fetch (subject to CORS).
- `powman.reset_into_msc()` shows a message instead of rebooting.

## What it does not prove

- No raw sockets: Camera, Copilot, and similar socket apps need hardware.
- Bluetooth is an inert stub; IR does nothing.
- Compiled `.mpy` modules need a matching MicroPython runtime and supported
  features; test the specific imports rather than treating all `.mpy` files
  as unsupported. Native/viper code is adapted, not real hardware execution.
- Speed, memory, battery, display timing, touch feel, and real network
  failures differ from the RP2350.

`validate_app.py --target emulator` warns about some of these limits.
