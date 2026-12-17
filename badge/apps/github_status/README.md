# GitHub Status

Check GitHub service health over Wi-Fi with a colour display and white case light alerts.

Set up Wi-Fi in **Settings**, then open **GitHub Status**. The app checks the
[public GitHub Status feed](https://www.githubstatus.com/api/v2/summary.json)
every minute. No GitHub sign-in or token is needed. It monitors GitHub's public
services, not a private GitHub Enterprise Server instance.

Affected services appear first. Use the direction buttons to switch pages,
**Select** to refresh, **Menu** to toggle the lights and **Home** to exit.

| Screen | White case LEDs |
| --- | --- |
| Green: operational | Off |
| Blue: maintenance | Steady glow |
| Amber: degraded service | Breathe from off to full brightness and back over four seconds |
| Red: partial or major outage | One full-brightness flash per second (half a second on, half a second off) |
| Grey: no current reading | Off |

If an update fails, the last successful readings stay grey until the next
successful check. The app retries after 30 seconds. No readings are written
to flash. If Wi-Fi isn't configured, set it up in Settings and reopen the app.
