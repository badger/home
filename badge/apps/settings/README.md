# Settings

Edit network, profile, and backlight settings.

## Usage

Use the direction controls and Select to edit Wi-Fi, GitHub username, contact name, and backlight settings. Other apps use these details.

## Battery estimate

The Battery row shows the remaining battery life as hours and minutes, plus the current charge. Readings are logged from every frame of every app and the menu (a hook installed by `main.py` via the shared `/system/battery_info.py`), saved under `/state`, and used to fit the drain rate. It shows "Learning..." until about 15 minutes of discharge data (at least a 2% drop) exists, "Charging" while on USB power, and clears the log whenever the badge is charged.

## Battery percentage

The Battery percentage row (SELECT, LEFT or RIGHT toggles it) turns the `NN%` label beside the battery icon on or off in the menu and Settings. It is on by default.

## Battery usage

Select the **Battery** row to open a usage view. While the badge runs on
battery, `battery_info` attributes elapsed time and percent lost to the running
app, the backlight level and the case lights (saved in `/state/battery_usage.json`).
The view lists the highest drains in %/h and a tip. These are statistical
estimates, not measured power, and become useful after a few hours of use.
