# Settings

Edit network, profile, and backlight settings.

## Usage

Use the direction controls and Select to edit Wi-Fi, GitHub username, contact name, and backlight settings. Other apps use these details.

## Battery estimate

The Battery row shows the remaining battery life as hours and minutes, plus the current charge. While Settings is open it logs a small, capped set of battery readings under `/state` and fits the drain rate. It shows "Learning..." until about 15 minutes of discharge data (at least a 2% drop) exists, "Charging" while on USB power, and clears the log whenever the badge is charged. Estimates only improve while Settings is open, so keep it open for a while for a first reading. Other apps can feed the estimate by calling the same sampling routine.
