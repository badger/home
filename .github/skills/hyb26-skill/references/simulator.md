# Badge Simulator canvas and browser fallback

## Required canvas in the GitHub Copilot app

Whenever the `badge-simulator` canvas is available, open it for every app
build, change, run, try, or deployment request. For existing apps, open it
before editing; for new apps, scaffold the folder and immediately open it
before implementing. A link to the browser editor is not a substitute.

Call `open_canvas` with:

```json
{
  "canvasId": "badge-simulator",
  "instanceId": "badge-preview",
  "input": { "app": "my_app" }
}
```

The app value is the folder under `badge/apps`, not a path. Reuse that panel
handle with `invoke_canvas_action`; use `load_app` with `{ "app": "my_app" }`
to switch apps, and `open_canvas` to focus the panel again. Keep it visible
while building; saves trigger automatic reloads.

Inspect action schemas with `list_canvas_capabilities`. Run `check_app`,
exercise the app with `run_script` or `wait_for`, inspect `get_output` for
tracebacks, and view a `screenshot` for rendering. Use `record` for motion
and `rotate` for orientation. HOME calls the app's `on_exit` and restarts it
in the canvas; there is no launcher menu, so this cannot verify the physical
badge's HOME-to-menu path or installed menu dependencies.

After verifying it is running, end the app-building reply by reminding the
user that the app is running in the Badge Simulator and that **Deploy** will
install it on their connected badge. Deploy directly only on an explicit
skip-simulator request, a request from **Deploy**, or when the canvas is
unavailable. Report canvas failures rather than silently skipping it.

## Browser fallback

When the canvas is unavailable, `badger/badger.github.io` hosts a browser
simulator built on `pimoroni/badgeware-web-simulator` with MicroPython compiled
to WebAssembly. Use it for layout and logic checks; physical badge behavior
still requires hardware testing.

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
- Cannot load `.mpy` files; native/viper code is adapted, not real.
- Speed, memory, battery, display timing, touch feel, and real network
  failures differ from the RP2350.

`validate_app.py --target emulator` warns about some of these limits.
