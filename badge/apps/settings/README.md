# Settings

Edit network, profile, backlight and battery settings, and see how long the battery will last.

## Usage

Use UP and DOWN to choose a row.

| Row | Controls |
| --- | --- |
| Wi-Fi, GitHub username, contact name, LinkedIn | SELECT opens the on-screen keyboard; BACK deletes a character |
| Backlight | LEFT and RIGHT adjust the level |
| Battery | Shows the remaining time and charge; SELECT opens the usage view |
| Battery percentage | SELECT, LEFT or RIGHT turns the `NN%` label next to battery icons on or off (on by default) |

Other apps use the saved Wi-Fi and profile details.

## Battery estimate

The Battery row shows the remaining time (for example `~3h 20m left`) and the charge. It shows "Learning..." until about 15 minutes on battery have dropped the charge by at least 2%, and "Charging" on USB power. Charging clears the estimate, which then relearns.

## Battery usage

SELECT on the Battery row lists the biggest drains in %/h, per app, backlight level and case lights, plus a tip. These are statistical estimates from percent readings, not measured power, and need a few hours of varied use to be reliable. BACK or SELECT returns to the list.

## Battery percentage in other apps

The percentage label in the menu and the lightning bolt shown while charging follow the Battery percentage setting.

## System files

Readings come from every app and the menu through a hook that `badge/main.py` installs using the shared `/system/battery_info.py`, so both files must be installed on the badge. Without them Settings does not start. Data is stored in `/state/battery_log.json`, `/state/battery_usage.json` and `/state/battery_prefs.json`. No network or extra hardware is needed.
