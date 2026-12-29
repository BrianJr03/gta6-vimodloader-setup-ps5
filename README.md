# VIModLoader setup for GTA VI on PS5

A Python script that installs [VIModLoader](https://github.com/flashierpeak/VIModLoader) and its supported GTA VI mods on a jailbroken PS5, from your computer. It downloads each mod from its own page, puts the files in the right folders and copies them over your network.

This is an unofficial helper. VIModLoader and the mods are other people's work, and none of their files are in this repo.

> [!WARNING]
> VIModLoader is a beta. The game can close without warning, and sending the loader can shut the console down. Back up your saves first, play single player only and stay offline. You do this at your own risk.

## Does it work on my PS5?

| Game version | Firmware | Status |
|---|---|---|
| 01.003.001 | 14.42 | **Tested with this script** on a backup copy (PPSA38500), with "datos" on and VIModLoader beta 0.35: Kerosene, SuperGTA, VI Emotes, Fight Club VI and Homestead work together |
| 01.003.001 | 14.40 | VIModLoader's README: a user got Kerosene running |
| 01.002.001 | 14.42 | VIModLoader's README: a user reports that beta 0.34 works |
| 01.002.001 | 13.42 | VIModLoader's README: tested with an earlier build of beta 0.35 |

With any other game version, the game opens without mods. Your game version is under **Options > Information** on the game's icon, and your firmware is in **Settings > System > System Software**.

## What you need

- A jailbroken PS5 running [Payload Manager](https://github.com/itsPLK/ps5-payload-manager) (port 8084)
- Your own copy of GTA VI, in a version from the table
- A computer on the same network, with [Python](https://www.python.org/downloads/) 3.8 or newer

## Set it up

On Windows, type `python` instead of `python3`.

1. Make a manual save in GTA VI, back up your saves and close the game.
2. Take other GTA VI mods, such as Leonida or Malice, out of Payload Manager's **Autoload** tab. Restart the PS5 and jailbreak it again. VIModLoader can't run beside them.
3. Download [`vimod.py`](vimod.py) into a folder of its own and open a terminal there.
4. Install VIModLoader and Kerosene, with your PS5's address from **Settings > Network > View Connection Status**:
   ```sh
   python3 vimod.py 192.168.1.50
   ```
   If no FTP server is running on the PS5, the script offers to start one. Answer `y`.
5. Start VIModLoader, and answer `y`:
   ```sh
   python3 vimod.py --start
   ```
6. Wait for its message on the PS5, then open GTA VI and load your save. On foot, press **R1 + D-pad left**. Kerosene's menu should open.

### "This version of the game is not supported"

If you see this with a game version from the table, close the game, run this and open the game again:

```sh
python3 vimod.py --data-mode on
```

It writes `datos` to `/data/vp_mode` on the PS5. VIModLoader then goes in through the game's data only. That suits backup copies on newer firmware, which load at a different address each time. The setting is in VIModLoader's source, but its author doesn't document it. It stays on until you run `--data-mode off`.

## Add more mods

Pick the mods you want from a list:

```sh
python3 vimod.py --choose
```

Type their numbers or names in the order you want them, or `all`. Then close GTA VI and run:

```sh
python3 vimod.py --next
```

It installs the next mod on your list and tells you how to try it. Test it in the game, close the game and run the same command again until your list is done. One mod at a time makes it easy to see which one causes a problem. Run `--choose` again whenever you want a different list. It doesn't remove mods that are already on the PS5; do that on VIModLoader's page there.

You only need to start VIModLoader again after the PS5 restarts.

| Number | Mod | Version | How to open it |
|---|---|---|---|
| 1 | [Kerosene](https://github.com/ACDevkit/Kerosene) | 0.14.5-alpha | R1 + D-pad left |
| 2 | [SuperGTA](https://github.com/iDannyMZ/SuperGTA) | 1.2.11 | R1 + D-pad up, then choose **Powers** |
| 3 | [VI Emotes](https://github.com/skicarver522/VI-Emotes) | 1.2.1 | Hold D-pad left, on foot |
| 4 | [Fight Club VI](https://github.com/eyedeuh/Fight-Club-VI) | 0.3.13-beta | After 10 PM, go to one of its places on the map and talk to Abel |
| 5 | [Homestead](https://git.gtahub.st/seven/homestead) | 0.5.3 | On foot, press the touchpad in, keep it pressed and press Options. Needs VIModLoader beta 0.35 |
| 6 | [Real Vehicles Pack](https://github.com/Politohh/gta6-real-vehicles-pack) | 1.0.0-wip | Replaces the game's cars. 3.7 GB download; have about 10 GB free on the PS5 |

These are the versions VIModLoader's author tested. The first five are also confirmed with this script, all installed at once. The Real Vehicles Pack has not been tried with it yet.

Known gaps on PS5:

- **SuperGTA:** its camera zoom and gore effects turn themselves off, and some effect models may be missing. You may see "the models will not show up".
- **Homestead:** beds, the gym and the phone app don't work.
- **Fight Club VI:** lower frame rate and no cash prizes.

[VISE](https://github.com/letilav0/VISE) 1.1.0 is added when a mod needs it.

## All commands

| Command | What it does |
|---|---|
| `--choose` | Pick the mods you want from a list. Or name them: `--choose supergta,homestead` |
| `--next` | Install the next mod on your list. Asks for the list if you haven't picked one |
| `--mods supergta,emotes` | Install the mods you name, all at once: `kerosene`, `supergta`, `emotes`, `fightclub`, `homestead`, `realcars`, `vise`, or `all` (everything but `realcars`) |
| `--add SomeMod.zip` | Install another mod you downloaded. It may work, work in part or crash |
| `--start` | Start VIModLoader. Asks first |
| `--log` | Save VIModLoader's log, which is in Spanish, and explain it in English. Also saves the logs that mods such as Homestead write |
| `--check` | Look for newer versions |
| `--newest` | Use the newest versions, not the tested ones |
| `--usb E:\` | Put the mods on a USB drive, not on the PS5 |
| `--data-mode on` or `off` | Turn the "datos" setting on or off |

The script remembers your PS5's address and sends only new or changed files.

## If something goes wrong

| Problem | Try this |
|---|---|
| Any crash, or a mod doesn't show up | Run `python3 vimod.py --log`. Then turn off all mods but one on VIModLoader's page on the PS5 |
| The FTP server doesn't start | In Payload Manager, install **zftpd** 1.7.3 or newer from **Get Payloads**, launch it and run the script again. The official ftpsrv 0.23 doesn't know firmware 14.42 |
| A download fails | Download the .zip from the mod's page and use `--add` |
| `CERTIFICATE_VERIFY_FAILED` on a Mac | Run `open /Applications/Python*/Install\ Certificates.command` |
| You want to change VIModLoader's version | Restart the PS5 first. Replacing it while it runs has shut consoles down |
| Homestead says homes are unavailable, or its menu closes at once | Use Homestead 0.5.3 with VIModLoader beta 0.35. Version 0.3.1 has a bug late in the story, and 0.4.0 and newer need beta 0.35 |

## What the script does on your PS5

- Copies mods to `/data/GTAVI-MODS`.
- Adds VIModLoader to Payload Manager's list, checked against a known SHA-256. It starts only when you say so.
- If needed, and only after asking, starts [drakmor's ftpsrv](https://github.com/drakmor/ftpsrv). It lets anyone on your network reach the PS5's files until the console restarts, so use a network you trust.
- Writes `/data/vp_mode` only when you use `--data-mode on`.

## Credits

[VIModLoader](https://github.com/flashierpeak/VIModLoader) by flashierpeak, [Payload Manager](https://github.com/itsPLK/ps5-payload-manager) by itsPLK, [ftpsrv](https://github.com/ps5-payload-dev/ftpsrv) by John Törnblom and [drakmor's fork](https://github.com/drakmor/ftpsrv), and the authors of every mod above. Please report problems with a mod on its own page.

Not affiliated with Rockstar Games, Take-Two or Sony. The script is under the [MIT licence](LICENSE); the loader and the mods have their own.
