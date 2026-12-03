# Custom menu icons

## How the menu chooses an icon

`badge/apps/menu/app.py` in `badger/home`:

- Apps whose folder name is in the menu's built-in `ICONS` table (for example
  `gallery`, `flappy`, `settings`) always use the built-in vector icon.
- Every other app loads `<app>/icon.png` (`ICON_FILE`) and draws it at
  48x48 in its tile. Missing or unreadable files fall back to the default icon.

So ship an `icon.png` that is square, at least 24x24, and ideally 48x48.
Keep it small (a paletted PNG is best). New app names get their own icon;
do not rename an app to borrow a built-in one.

## Badges whose menu ignores icon.png

The stock event firmware menu only uses the built-in `ICONS` table (confirmed
on a stock badge in October 2026).
[Gadgetoid's patch](https://gist.github.com/Gadgetoid/f72b85e6efe603bd02b2b730bbc40356)
adds the PNG loading shown above. `badger/home` already includes it.

Check the badge:

```bash
python3 scripts/badge_serial.py info          # "menu icon.png support: yes/no"
mpremote connect PORT exec "print('ICON_FILE' in open('/system/apps/menu/app.py').read())"
```

or search `BADGER/apps/menu/app.py` (or `BADGER/system/apps/menu/app.py`) for
`ICON_FILE`.

## Applying the patch

1. Put the badge in USB Disk Mode (see [usb-serial.md](usb-serial.md)).
2. Preview, then write:

   ```bash
   python3 scripts/patch_menu_icons.py
   python3 scripts/patch_menu_icons.py --write
   ```

   BADGER is found automatically; pass `--mount /path/to/BADGER` (Windows:
   `--mount E:\`) if it is somewhere else.
3. Eject BADGER (`badge_serial.py eject`). The badge restarts into the patched menu (press RESET if not).

The tool only edits `apps/menu/app.py`, is safe to rerun (it detects an
already patched menu), saves the original to
`BADGER/.badge-app-backups/menu-app.py-<timestamp>`, and refuses to touch a
menu whose code does not match the expected anchors. In that case, inspect the
installed source and compare it with the gist by hand, or use the complete
menu upgrade below with approval. Do not substitute only the repository's
`app.py` or alter compiled modules for an icon-only patch.

To patch a local file instead of a badge: `--file path/to/app.py --write`.
To undo: copy the backup over `apps/menu/app.py`.

## Upgrade the badge menu to include achievements

Prefer upgrading to a complete current menu over keeping the old menu when
the user wants achievements or a newer menu. This is a system-menu upgrade,
not an ordinary one-app deployment. Explain that scope and get approval
before writing unless the user already explicitly requested the upgrade.

1. Read the connected badge's firmware identity and installed menu files.
   Choose one `badger/home` revision whose menu is compatible with that
   firmware. Check the dependencies used by that revision, including
   `badgeware.State`, `badgeware.ir`, `aye_arr.nec.remotes.descriptor`,
   `easing`, the display/runtime APIs, and compiled-module compatibility.
   Check `pico3d` if using the menu's 3D Mona support. The current menu's
   Python sources for compiled helpers are under `menu/src/`. Do not assume
   that a newer source checkout proves an older firmware supports these APIs.
   The current menu may migrate `/state/awards.json` to
   `/state/achievements.json` and delete the old awards file on its first
   boot; it can also read `/state/quest.json`. Before accessing saved data,
   explain this migration and obtain explicit approval to snapshot the relevant
   state and restore it if rollback is needed. Approval for a menu upgrade
   alone is not approval to read or copy personal saved data.
   If approval is not granted, stop before replacing or booting the new menu.
   While still in serial mode, privately back up the existing
   `/state/awards.json`, `/state/achievements.json`, and `/state/quest.json`
   to a secure location outside the repository, and record which were absent.
   Verify each backup without printing its contents. Keep serial operations
   sequential; never read or copy `secrets.py` or unrelated state.
2. Enter USB Disk Mode. Resolve `apps/menu` versus `system/apps/menu`, check
   available space, and back up the **entire installed menu directory** outside
   the active `apps` tree (for example under `BADGER/.badge-app-backups/`).
   The BADGER volume is `/system`, not `/state`; the serial backup above must
   be completed before switching modes. Do not touch `secrets.py`.
3. Stage the **complete** `badge/apps/menu/` directory from the chosen revision
   outside the active `apps` tree. Include `__init__.py`, `app.py`,
   `achievements.py`, `celebration.py`, `gallery.py`, `silhouettes.py`,
   all supplied `.mpy` helpers, and the `awards/`, `photos/`, `anim/`, and
   model assets. Compare the staged file list and contents with the source
   before replacing the installed directory. Do not merge a few files into
   the old menu or leave stale modules from another revision.
4. Replace the menu directory with the staged bundle, keeping the backup for
   rollback. Do **not** use `deploy_app.py`: it intentionally refuses `menu`
   and excludes `.mpy` files needed by this bundle. This is an approved,
   separately reviewed system-file copy through USB Disk Mode.
5. Eject, rediscover the serial port, and finish with
   `mpremote connect PORT reset`. Verify menu startup, the achievements tile,
   custom app icons, app launch, HOME-to-menu, and reopening the app on the
   badge. Verify IR achievement reception separately if that feature is
   required. The simulator has no launcher and cannot prove these checks.

If dependencies or compiled modules do not match, stop before replacing the
menu. Report the exact blocker; a firmware upgrade needs a separate deliberate
decision. If the new menu fails, capture the traceback and restore the whole
known-good menu backup through USB Disk Mode. After returning to serial mode,
restore the approved state snapshot through the writable `/state` filesystem,
including the original absence of files that the new menu created. Before
overwriting or removing any current state, preserve it separately and confirm
rollback with the user: progress earned after the snapshot could otherwise be
lost. Restore only these affected files, verify the results privately, then
reset and check the old menu. Do not silently disable achievements or claim
that a file copy proves HOME works.

## Missing achievements module on HOME

The current repository menu depends on `achievements` and other modules that
older event firmware may not ship. Copying the repository's `app.py` (or
`__init__.py`) onto such a badge can break startup or returning HOME with
`ImportError: no module named 'achievements'`. This is a mismatched menu,
not a reason to add an achievements dependency to the new app.

Inspect the traceback and installed menu first. Prefer the complete,
firmware-compatible menu upgrade above to include achievements and its
dependencies, rather than adding just the missing file.

If an upgrade is blocked or fails, use USB Disk Mode to restore the original
menu from a known firmware-matched backup. The icon patch tool saves its
original `app.py` under
`BADGER/.badge-app-backups/menu-app.py-<timestamp>`; choose a backup from before
the incompatible replacement, not a backup of the already broken menu.
For an icon-only fallback, use the in-place patch, eject, reset, launch the app,
press HOME, and reopen it. Do not remove the achievements import, create a
dummy module, or copy newer menu dependencies piecemeal. If neither a compatible
upgrade nor a matching backup is available, report the recovery blocker.
