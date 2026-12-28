#!/usr/bin/env python3
"""Sets up VIModLoader and its GTA VI mods on a jailbroken PS5, from your computer.

    python vimod.py 192.168.1.50                          VIModLoader and Kerosene
    python vimod.py --choose                              pick the mods you want from a list
    python vimod.py --next                                install the next one you picked
    python vimod.py --mods kerosene,supergta,emotes       more mods (the address is remembered)
    python vimod.py --mods all                            all but the 3.7 GB car pack
    python vimod.py --add SomeMod.zip                     any other mod you downloaded
    python vimod.py --start                               send VIModLoader to the PS5 now
    python vimod.py --log                                 save its log and say what it means
    python vimod.py --check                               are there newer versions?
    python vimod.py --usb E:\\ --mods kerosene             put the mods on a USB drive instead
    python vimod.py --data-mode on                        for "this version of the game is not supported"

Needs Python 3.8 or newer and nothing else. On the PS5: Payload Manager (port 8084). Files are copied through an FTP
server on the PS5; if none is running, this offers to start one that knows firmware 14.42 (drakmor's ftpsrv). Close
GTA VI first. Everything is downloaded from the mods' own pages; the versions
are the ones VIModLoader's author tested, unless you add --newest.
"""
import argparse
import ftplib
import hashlib
import io
import ipaddress
import json
import re
import shutil
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

CMD = "python vimod.py" if sys.platform == "win32" else "python3 vimod.py"
HERE = Path(__file__).resolve().parent
WORK = HERE / "vimod-files"
SAVED = WORK / "settings.json"
REMOTE = "/data/GTAVI-MODS"
MODE_FILE = "/data/vp_mode"
MOD_SAVES = "/data/viceport/saves"                # VIModLoader keeps what mods write here: a/b.log as a+b.log
FTP_PORTS = (2121, 2120)                         # ftpsrv, zftpd
MANAGER_PORT, REPLAY_PORT = 8084, 9896

LOADER = "VImodloader-beta-0.35.elf"
LOADER_URL = "https://raw.githubusercontent.com/flashierpeak/VIModLoader/beta-0.35/release/" + LOADER
LOADER_SHA = "109bceaea5ec764fa9100afa64ea76562937f2bf2061e9a7a59815a15a640e8d"

# The official ftpsrv 0.23 does not know firmware 14.42 and stops at once there. This one knows it.
FTPSRV = "ftpsrv-drakmor_1.16.2-ng.elf"
FTPSRV_URL = "https://github.com/drakmor/ftpsrv/releases/download/1.16.2-ng/ftpsrv-ps5.elf"
FTPSRV_SHA = "284783dbf014235c44904ed83a2900398576191ce49dc2ccdc258d802a35a673"

GITHUB = "https://api.github.com/repos/"
# asset: which file of the release. find: a file that must be in the zip; it shows where the mod starts in there.
# take: what to copy from there. to: the folder on the PS5, inside GTAVI-MODS.
MODS = {
    "kerosene": dict(api=GITHUB + "ACDevkit/Kerosene", page="https://github.com/ACDevkit/Kerosene/releases", tag="v0.14.5-alpha",
                     asset=r"Kerosene-.*victory-darner\.zip", find="Kerosene.asi", take=["Kerosene.asi", "Kerosene/"], to=""),
    "homestead": dict(api="https://git.gtahub.st/api/v1/repos/seven/homestead", page="https://git.gtahub.st/seven/homestead/releases",
                      tag="0.5.3", asset=r"Homestead-v?[\d.]+\.zip", find="homestead.dll", take=["homestead.dll", "Homestead/"], to=""),
    "fightclub": dict(api=GITHUB + "eyedeuh/Fight-Club-VI", page="https://github.com/eyedeuh/Fight-Club-VI/releases", tag="v0.3.13-beta",
                      asset=r"(?!.*LARP).*\.zip", find="fight_club.dll", take=["fight_club.dll", "FightClub/"], to=""),
    "vise": dict(api=GITHUB + "letilav0/VISE", page="https://github.com/letilav0/VISE/releases", tag="v1.1.0",
                 asset=r"VISE-Runner-Bundle-.*windows-x64\.zip", find="plugins/vise-luau.asi", take=["plugins/vise-luau.asi"], to="VISE"),
    "supergta": dict(api=GITHUB + "iDannyMZ/SuperGTA", page="https://github.com/iDannyMZ/SuperGTA/releases", tag="v1.2.11",
                     asset=r".*without-VISE.*\.zip", find="packages/", take=["mods/", "packages/"], to="SuperGTA", needs="vise"),
    "emotes": dict(api=GITHUB + "skicarver522/VI-Emotes", page="https://github.com/skicarver522/VI-Emotes/releases", tag="v1.2.1",
                   asset=r"(?!.*hotfix).*\.zip", find="scripts/", take=["plugins/", "scripts/"], to="VI-Emotes", needs="vise"),
    "realcars": dict(api=GITHUB + "Politohh/gta6-real-vehicles-pack", page="https://github.com/Politohh/gta6-real-vehicles-pack/releases",
                     tag="v1.0.0-wip", files=["levels.o6tail.part1", "levels.o6tail.part2", "pack-extras.zip"], to="Real Vehicles Pack"),
}
BY_NAME = {"kerosene": "kerosene", "homestead": "homestead", "fightclub": "fight.?club", "vise": "vise-runner",
           "supergta": "supergta", "emotes": "vi.?emotes"}
# What --choose offers: a file that shows the mod was sent, and how to try it. The order is the suggested one.
ORDER = {
    "kerosene": ("Kerosene.asi", "On foot, press R1 + D-pad left.",
        "mod menu: vehicles, people, weapons, objects"),
    "supergta": ("SuperGTA/", "Press R1 + D-pad up and choose Powers. Then R1 + L1 takes off.",
        "superhero powers: flying, heat vision, punches"),
    "emotes": ("VI-Emotes/", "On foot, hold D-pad left, pick one with the right stick and let go.",
        "emote wheel"),
    "fightclub": ("fight_club.dll", "After 10 PM in the game, go to one of its three places on the map and talk to Abel.",
        "fight nights after 10 PM; lowers the frame rate"),
    "homestead": ("homestead.dll", "On foot, press the touchpad in, keep it pressed and press Options.",
        "buy and furnish houses"),
    "realcars": ("Real Vehicles Pack/", "Wait for \"Mods ready. You can open the game now.\" first. Then look at the cars around you.",
        "real car models; 3.7 GB download"),
}
OTHERS = ("leonida", "malice", "mission-replay", "openleonida", "vicetuner", "ps5debug")
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Problem(Exception):
    pass


# ---------------------------------------------------------------- downloads

def certificates(system="/etc/ssl/cert.pem"):
    """Python from python.org comes to a Mac without certificates to check sites with; macOS has its own in this file."""
    context = ssl.create_default_context()
    if sys.platform == "darwin" and Path(system).is_file():
        context.load_verify_locations(system)
    return context


def fetch(url, accept="*/*"):
    request = urllib.request.Request(url, headers={"User-Agent": "vimod-setup", "Accept": accept})
    return urllib.request.urlopen(request, timeout=60, context=certificates())


def releases(mod):
    try:
        with fetch(mod["api"] + "/releases?per_page=100&limit=50", "application/json") as answer:
            return [r for r in json.load(answer) if not r.get("draft")]
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Problem("GitHub allows only so many requests an hour. Wait an hour and run this again.")
        raise Problem(f"{mod['api']} answered {e.code}.")
    except (OSError, ValueError) as e:
        raise Problem(f"could not reach {mod['api']}: {e}")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def download(url, to, size=None, sha=None):
    if to.is_file() and (size is None or to.stat().st_size == size) and (sha is None or sha256(to) == sha):
        return to
    to.parent.mkdir(parents=True, exist_ok=True)
    part = to.with_name(to.name + ".part")
    print(f"  downloading {to.name}" + (f" ({size / 1e6:.0f} MB)" if size else ""))
    with fetch(url) as answer, open(part, "wb") as f:
        shutil.copyfileobj(answer, f, 1 << 20)
    if size is not None and part.stat().st_size != size:
        raise Problem(f"{to.name} did not arrive whole. Run this again.")
    if sha is not None and sha256(part) != sha:
        part.unlink()
        raise Problem(f"{to.name} is not the file its page says it is. It was deleted.")
    part.replace(to)
    return to


def get_mod(name, newest):
    """The downloaded files of a mod."""
    mod = MODS[name]
    by_hand = f"Download it yourself from {mod['page']} and use: {CMD} --add <the file>"
    try:
        all_of_them = releases(mod)
        release = all_of_them[0] if newest and all_of_them else next(
            (r for r in all_of_them if r["tag_name"].lstrip("v") == mod["tag"].lstrip("v")), None)
        if not release:
            raise Problem(f"version {mod['tag']} is not on its page any more; try --newest.")
        assets = release.get("assets") or []
        wanted = mod.get("files")
        if wanted:
            picked = [a for a in assets if a["name"] in wanted]
            if len(picked) != len(wanted):
                raise Problem("its release does not have all three files.")
        else:
            picked = [a for a in assets if re.fullmatch(mod["asset"], a["name"], re.I)]
            if len(picked) > 1:                  # one zip for each PC program: Vodka's has the plain layout
                picked = [a for a in picked if "vodka" in a["name"].lower()] or picked
            if len(picked) != 1:
                raise Problem("can't tell which file is the right one: " + (", ".join(a["name"] for a in assets) or "none there"))
        out = []
        for a in picked:
            digest = a.get("digest") or ""
            out.append(download(a["browser_download_url"], WORK / "downloads" / name / release["tag_name"] / a["name"], a.get("size"),
                                digest[7:] if digest.startswith("sha256:") else None))
        return release["tag_name"], out
    except (OSError, KeyError) as e:
        raise Problem(f"{e}. {by_hand}")
    except Problem as e:
        raise Problem(f"{e}\n    {by_hand}")


# ---------------------------------------------------------------- which file goes where

def names_in(z):
    names = {}
    for info in z.infolist():
        name = info.filename.replace("\\", "/")
        parts = PurePosixPath(name).parts
        if info.is_dir() or not parts:
            continue
        if name.startswith("/") or ".." in parts or ":" in parts[0]:
            raise Problem(f"the zip has a strange path ({name}); not used.")
        if parts[0] != "__MACOSX" and not parts[-1].startswith("."):
            names[name] = info
    return names


def start_of(names, find):
    """The folder in the zip that `find` is in; the one highest up."""
    low = find.lower()
    found = set()
    for name in names:
        at = ("/" + name.lower()).find("/" + low) if low.endswith("/") else (len(name) - len(low) if ("/" + name.lower()).endswith("/" + low) else -1)
        if at >= 0:
            found.add(name[:at])
    return min(found, key=lambda f: (f.count("/"), f)) if found else None


def unpack(z, names, base, take, to, out):
    count = 0
    for name, info in names.items():
        inside = name[len(base):]
        if not name.startswith(base):
            continue
        for want in take:
            if inside.lower() == want.lower() or (want.endswith("/") and inside.lower().startswith(want.lower())):
                target = out / to / inside
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst, 1 << 20)
                count += 1
                break
    return count


def lay_out(name, files, out):
    mod = MODS[name]
    if mod.get("files"):
        (out / mod["to"]).mkdir(parents=True, exist_ok=True)
        for f in files:
            shutil.copyfile(f, out / mod["to"] / f.name)
        return
    with zipfile.ZipFile(files[0]) as z:
        names = names_in(z)
        base = start_of(names, mod["find"])
        if base is None:
            raise Problem(f"{files[0].name} is packed differently: {mod['find']} is not in it.")
        unpack(z, names, base, mod["take"], mod["to"], out)
        for want in mod["take"]:
            here = out / mod["to"] / want
            if not here.exists():
                raise Problem(f"{files[0].name} is packed differently: {want} is not in it.")


def lay_out_any(path, out):
    """A mod this script doesn't know: the same rules as VIModLoader's own installer, and script mods."""
    if not zipfile.is_zipfile(path):
        raise Problem(f"{path.name} is not a .zip. Extract it and pack its files as a .zip.")
    with zipfile.ZipFile(path) as z:
        names = names_in(z)
        for known, called in BY_NAME.items():    # one of the known mods, downloaded by hand
            if re.match(called, path.name, re.I) and start_of(names, MODS[known]["find"]) is not None:
                lay_out(known, [path], out)
                return known
        folder = re.sub(r'[<>:"/\\|?*]', "_", path.stem).strip(". ") or "mod"
        tops = ("plugins/", "scripts/", "packages/", "mods/")
        bases = [b for b in (start_of(names, t) for t in tops) if b is not None]
        code = [n for n in names if n.lower().endswith((".asi", ".dll"))]
        if bases:
            base = min(bases, key=lambda b: (b.count("/"), b))
            unpack(z, names, base, tops, folder, out)
        elif code:
            top = min(code, key=lambda n: (n.count("/"), n))
            base = top[:top.rfind("/") + 1]
            unpack(z, names, base, [n[len(base):] for n in names if n.startswith(base)], folder + "/mods", out)
        else:
            raise Problem(f"{path.name} has no .asi or .dll and no plugins, scripts, packages or mods folder: VIModLoader can't use it.")
        if any(n.lower().endswith((".luau", ".lua")) for n in names):
            print("  this looks like a script mod: it probably needs VISE too (--mods vise)")
        return folder


# ---------------------------------------------------------------- the PS5

class Console:
    def __init__(self, ip):
        self.ip = ip
        self.made = set()
        if self.connect():
            return
        by_hand = ("\n    In Payload Manager on the PS5, install zftpd (1.7.3 or newer) from Get Payloads, launch it and run this again."
                   "\n    The official ftpsrv 0.23 does not run on firmware 14.42.")
        print(f"No FTP server is running on the PS5. This can send {FTPSRV} to Payload Manager and start it.")
        if input("Do that now? (y/n) ").strip().lower() not in ("y", "yes"):
            raise Problem("the files need an FTP server." + by_hand)
        try:
            launch(ip, FTPSRV, download(FTPSRV_URL, WORK / FTPSRV, sha=FTPSRV_SHA).read_bytes())
        except (Problem, OSError) as e:
            raise Problem(f"could not start an FTP server: {e}{by_hand}")
        for _ in range(10):
            time.sleep(2)
            if self.connect():
                return
        raise Problem(f"the FTP server was sent to {ip}, but does not answer.{by_hand}")

    def connect(self):
        for port in FTP_PORTS:
            try:
                self.ftp = ftplib.FTP()
                self.ftp.connect(self.ip, port, timeout=5)
                self.ftp.sock.settimeout(60)
                self.ftp.timeout = 60
                self.ftp.login()
                self.ftp.voidcmd("TYPE I")
                return True
            except (OSError, ftplib.Error, EOFError):
                self.ftp.close()
        return False

    def folder(self, path):
        if path in self.made or path in ("/", "/data"):
            return
        self.folder(str(PurePosixPath(path).parent))
        try:
            self.ftp.mkd(path)
        except ftplib.error_perm:
            pass                                 # there already; the upload says so if it isn't
        self.made.add(path)

    def size(self, path):
        try:
            return self.ftp.size(path)
        except ftplib.Error:
            return None

    def put(self, source, path, size):
        self.folder(str(PurePosixPath(path).parent))
        self.ftp.storbinary("STOR " + path, source, 1 << 16)
        if self.size(path) != size:
            raise Problem(f"{path} did not arrive whole. Is the PS5's storage full?")

    def get(self, path):
        out = io.BytesIO()
        try:
            self.ftp.retrbinary("RETR " + path, out.write)
        except ftplib.error_perm:
            return None
        return out.getvalue()

    def close(self):
        try:
            self.ftp.quit()
        except (OSError, ftplib.Error, EOFError):
            pass


def upload(console, tree, saved):
    """Only what is new or changed."""
    known = saved.setdefault("sent", {}).setdefault(console.ip, {})
    files = sorted(p for p in tree.rglob("*") if p.is_file())
    sent = 0
    for i, p in enumerate(files, 1):
        path, size, sha = f"{REMOTE}/{p.relative_to(tree).as_posix()}", p.stat().st_size, sha256(p)
        if known.get(path) != sha or console.size(path) != size:
            known.pop(path, None)
            with open(p, "rb") as f:
                console.put(f, path, size)
            known[path] = sha
            sent += 1
        if i % 200 == 0 or i == len(files):
            print(f"  {i} of {len(files)} files checked, {sent} sent")
            save(saved)


def manager(ip, path, data=None, post=False):
    request = urllib.request.Request(f"http://{ip}:{MANAGER_PORT}{path}", data=data if data is not None else (b"" if post else None),
                                     method="POST" if post else "GET",
                                     headers={"X-PLDMGR-Request": "1", "Content-Type": "application/octet-stream"})
    with LOCAL.open(request, timeout=60) as answer:
        return answer.read()


def loader_file():
    return download(LOADER_URL, WORK / LOADER, sha=LOADER_SHA)


def add_payload(ip, name, data):
    """Puts it into Payload Manager's list. Does not start it."""
    try:
        manager(ip, f"/manage:upload?filename={urllib.parse.quote(name)}&mode=replace", data, post=True)
    except OSError as e:
        raise Problem(f"Payload Manager did not take {name} at {ip}:{MANAGER_PORT} ({e}). Open it on the PS5 and run this again.")


def launch(ip, name, data):
    add_payload(ip, name, data)
    try:
        slot = json.loads(manager(ip, f"/manage:check?filename={urllib.parse.quote(name)}"))["existing"]["slot"]
        manager(ip, "/loadpayload:" + urllib.parse.quote(slot), post=True)
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise Problem(f"{name} is in Payload Manager, but could not be started from here ({e}). Launch it there.")


def warn_others(ip):
    """Other GTA VI payloads that would get in the way. Only looks."""
    try:
        config = json.loads(manager(ip, "/get_config"))
        entries = str(config.get("AUTOLOAD_LIST", "")).split(",")
        found = [e.strip() for e in entries if any(o in e.lower() for o in OTHERS)]
        if found and config.get("AUTOLOAD_ENABLED"):
            print("\n! Take these out of Payload Manager's Autoload tab, then restart the PS5:")
            for e in found:
                print("   ", e)
    except (OSError, ValueError, AttributeError):
        print("\n! Could not look at Payload Manager's Autoload list. Check yourself that no other GTA VI mod is in it.")
    try:
        LOCAL.open(urllib.request.Request(f"http://{ip}:{REPLAY_PORT}/state", headers={"X-Mission-Replay": "1"}), timeout=3).close()
        print("! Mission Replay is running on the PS5. VIModLoader can't start beside it: restart the PS5 first.")
    except OSError:
        pass


# ---------------------------------------------------------------- the log

MEANS = [   # newest first in the log; the first one found from the end is what happened
    ("host instalado por datos", "It is in the game, by the data-only way (\"datos\"). Your mods should be there."),
    ("host instalado:", "It is in the game. Your mods should be there."),
    ("no reconozco este juego", f"It did not recognise the game and left it alone. Turn \"datos\" on: {CMD} --data-mode on. Then open the game again."),
    ("las casillas de los guiones no tienen lo que se espera", "Another mod is in the game already (Mission Replay, Malice?). Restart the PS5 without it."),
    ("no pude cambiar las casillas de los guiones", "It could not hook the game's scripts. Send this log to VIModLoader's author."),
    ("no queda relleno libre", "It found no free memory to work in: another mod is using it. Restart the PS5 without other mods."),
    ("init NO termino", "It got into the game, but did not finish starting. Try with one mod only."),
    ("no insisto con este juego", "The game did not give it memory. Try with one mod only."),
    ("no hay mods puestos", "There are no mods in " + REMOTE + ", or they are turned off on its page."),
]


def mod_logs(data):
    """The logs of the mods' own that VIModLoader says it kept."""
    found = re.findall(r"guardado(?: en disco)?: ([\w./ -]+\.log) \(", (data or b"").decode("utf-8", "replace"))
    return [name for name in dict.fromkeys(found) if ".." not in name]


def explain(text):
    best = max(((text.rfind(word), says) for word, says in MEANS), default=(-1, ""))
    lines = [best[1] if best[0] >= 0 else "No known message in it. If you did not open GTA VI yet, do that first."]
    lines += ["Missing: " + m for m in dict.fromkeys(re.findall(r"mods: falta (.+)", text))]
    return lines


# ---------------------------------------------------------------- the commands

def load():
    try:
        return json.loads(SAVED.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def save(saved):
    WORK.mkdir(exist_ok=True)
    SAVED.write_text(json.dumps(saved, indent=1), "utf-8")


def installed(saved, ip):
    """The mods this script has put on that PS5. Older versions of it kept only the files they sent."""
    done = saved.setdefault("installed", {})
    if ip not in done:
        sent = saved.get("sent", {}).get(ip, {})
        done[ip] = [m for m, (mark, _, _) in ORDER.items() if any(path.startswith(f"{REMOTE}/{mark}") for path in sent)]
    return done[ip]


def read_choice(text):
    """The mods named in it, by number or by name, in that order."""
    names, picked = list(ORDER), []
    for word in text.replace(",", " ").lower().split():
        if word == "all":
            picked += names
        elif word in ORDER:
            picked.append(word)
        elif word.isdecimal() and 1 <= int(word) <= len(names):
            picked.append(names[int(word) - 1])
        else:
            raise Problem(f"{word} is not one of: {', '.join(names)}, all, or a number from 1 to {len(names)}.")
    return list(dict.fromkeys(picked))


def choose(saved, ip, text=""):
    """Asks which mods --next should install, unless `text` says so already, and remembers it."""
    have = installed(saved, ip)
    if not text:
        print("Which mods do you want?\n")
        for i, (m, (_, _, about)) in enumerate(ORDER.items(), 1):
            print(f"  {i}. {m:<10} {about}" + ("  [installed]" if m in have else ""))
        print()
    while True:
        try:
            picked = read_choice(text or input("Numbers or names, in the order you want them, or all: "))
            if picked:
                break
        except Problem as e:
            if text:
                raise
            print(e)
    saved["chosen"] = picked
    save(saved)
    print("Your list: " + ", ".join(m + (" (installed)" if m in have else "") for m in picked))


def next_mod(saved, ip):
    return next((m for m in saved.get("chosen", ORDER) if m not in installed(saved, ip)), None)


def check():
    try:
        with fetch(GITHUB + "flashierpeak/VIModLoader/releases?per_page=1", "application/json") as answer:
            tag = json.load(answer)[0]["tag_name"]
        print(f"VIModLoader: {tag}" + ("" if tag in LOADER else "  <- newer than this script's (beta 0.35)"))
    except (OSError, ValueError, LookupError) as e:
        print(f"VIModLoader: could not look ({e})")
    for name, mod in MODS.items():
        try:
            tag = releases(mod)[0]["tag_name"]
            print(f"{name}: {tag}" + ("" if tag.lstrip("v") == mod["tag"].lstrip("v") else f"  (tested with VIModLoader: {mod['tag']})"))
        except (Problem, LookupError) as e:
            print(f"{name}: {e}")


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("ip", nargs="?", help="the PS5's address (Settings > Network > View Connection Status)")
    ask.add_argument("--mods", help="which, with commas: " + ", ".join(MODS) + ", all, or none")
    ask.add_argument("--next", action="store_true", help="install the next mod you picked that is not on the PS5 yet")
    ask.add_argument("--choose", nargs="?", const="", metavar="MODS", help="pick the mods for --next: from a list, or with commas: " + ", ".join(ORDER))
    ask.add_argument("--add", type=Path, nargs="+", default=[], help="zips of other mods")
    ask.add_argument("--newest", action="store_true", help="the newest versions, not the tested ones")
    ask.add_argument("--usb", type=Path, help="write to this USB drive, not to the PS5")
    ask.add_argument("--start", action="store_true", help="send VIModLoader now")
    ask.add_argument("--log", action="store_true", help="save VIModLoader's log and the mods' own")
    ask.add_argument("--check", action="store_true", help="look for newer versions")
    ask.add_argument("--data-mode", choices=["on", "off"], help="VIModLoader's \"datos\" setting, for games it does not recognise; does nothing else")
    args = ask.parse_args()
    if args.next and (args.mods or args.add or args.usb or args.start):
        ask.error("--next goes alone (or with --newest)")
    if args.choose is not None and (args.next or args.mods or args.add or args.usb or args.start):
        ask.error("--choose goes alone; run --next after it")
    if args.check:
        return check()
    saved = load()
    ip = args.ip or saved.get("ip")
    if not args.usb:
        ip = (ip or input("PS5 IP address: ")).strip()
        try:
            ipaddress.IPv4Address(ip)
        except ValueError:
            raise Problem(f"{ip} is not an address like 192.168.1.50.")
        saved["ip"] = ip
        save(saved)

    if args.log:
        console = Console(ip)
        data = console.get(REMOTE + "/VIModLoader.log")
        theirs = {name: console.get(f"{MOD_SAVES}/{name.replace('/', '+')}") for name in mod_logs(data)}
        console.close()
        if data is None:
            raise Problem(f"there is no log yet. Send VIModLoader first: {CMD} --start")
        (HERE / "VIModLoader-log.txt").write_bytes(data)
        print("Saved next to this script: VIModLoader-log.txt")
        for name, text in theirs.items():
            if text is not None:
                file = PurePosixPath(name).stem + "-log.txt"
                (HERE / file).write_bytes(text)
                print(f"  and the mod's own log: {file}")
        print("\n".join(explain(data.decode("utf-8", "replace"))))
        return
    if args.data_mode:
        console = Console(ip)
        set_mode(console, args.data_mode == "on")
        console.close()
        return

    if args.choose is not None:
        choose(saved, ip, args.choose)
        return print(f"Close GTA VI and run {CMD} --next to install the next one." if next_mod(saved, ip) else "They are all on the PS5 already.")
    if args.next:
        if "chosen" not in saved:
            choose(saved, ip)
        args.mods = next_mod(saved, ip)
        if not args.mods:
            return print(f"Every mod you picked is on the PS5. To pick more: {CMD} --choose")
        print(f"Next mod: {args.mods} ({saved['chosen'].index(args.mods) + 1} of {len(saved['chosen'])}). GTA VI has to be closed.")

    if args.start and not (args.mods or args.add):
        return ask_and_start(ip)

    chosen = [m.strip().lower() for m in (args.mods or ("none" if args.add else "kerosene")).split(",") if m.strip()]
    chosen = [m for m in MODS if m != "realcars"] if chosen == ["all"] else [] if chosen == ["none"] else chosen
    for m in chosen:
        if m not in MODS:
            raise Problem(f"{m} is not one of: {', '.join(MODS)}. For another mod use --add <its zip>.")
    for m in list(chosen):
        if MODS[m].get("needs") and MODS[m]["needs"] not in chosen:
            chosen.insert(0, MODS[m]["needs"])

    loader = loader_file()                       # first: without it nothing else is of use
    tree = WORK / "GTAVI-MODS"
    shutil.rmtree(tree, ignore_errors=True)
    tree.mkdir(parents=True)
    failed, ready, good = [], [], []
    for m in dict.fromkeys(chosen):
        print(m)
        part = WORK / "one"
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir()
        try:
            tag, files = get_mod(m, args.newest)
            lay_out(m, files, part)
            shutil.copytree(part, tree, dirs_exist_ok=True)
            ready.append(f"{m} {tag}")
            good.append(m)
        except (Problem, zipfile.BadZipFile) as e:
            failed.append(f"{m}: {e}")
    for path in args.add:
        print(path.name)
        try:
            ready.append(lay_out_any(path, tree))
        except (Problem, OSError, zipfile.BadZipFile) as e:
            failed.append(f"{path.name}: {e}")
    shutil.rmtree(WORK / "one", ignore_errors=True)

    if args.usb:
        if not args.usb.is_dir():
            raise Problem(f"{args.usb} is not there.")
        if ready:
            shutil.copytree(tree, args.usb / "GTAVI-MODS", dirs_exist_ok=True)
        shutil.copyfile(loader, args.usb / LOADER)
        print("\nOn the USB drive:", ", ".join(ready) or "no mods", "and the loader.")
    else:
        console = Console(ip)
        try:
            if ready:
                print("copying to the PS5")
                already = installed(saved, ip)
                upload(console, tree, saved)
                already += [m for m in good if m not in already]
        finally:
            save(saved)
            console.close()
        add_payload(ip, LOADER, loader.read_bytes())
        print("\nOn the PS5:", ", ".join(ready) or "no new mods", "\nVIModLoader is in Payload Manager's list. It was not started.")
        warn_others(ip)
        if not failed and args.start:
            ask_and_start(ip)
        elif good:
            print(f"\nIf VIModLoader is not running yet: {CMD} --start. Then open GTA VI and try it:")
            for m in good:
                if m in ORDER:
                    print(f"  {m}: {ORDER[m][1]}")
            if args.next:
                left = next_mod(saved, ip)
                print(f"\nAfter that, close the game and run {CMD} --next for {left}." if left else "\nThat was the last mod you picked.")
        elif not failed:
            print(f"\nIf VIModLoader is not running yet: {CMD} --start. Then open GTA VI.")
    if failed:
        raise Problem("not done:\n  " + "\n  ".join(failed))


def set_mode(console, on):
    if on:
        console.put(io.BytesIO(b"datos\n"), MODE_FILE, 6)
        print("The \"datos\" setting is on.")
    elif console.size(MODE_FILE) is None:
        print("The \"datos\" setting was not on.")
    else:
        console.ftp.delete(MODE_FILE)
        print("The \"datos\" setting is off.")


def ask_and_start(ip):
    warn_others(ip)
    print("\nBefore you go on: save in GTA VI and close it. Sending the loader has shut some consoles down.")
    print("If VIModLoader ran since the last restart of the PS5, restart it first.")
    if input("Send it now? (y/n) ").strip().lower() not in ("y", "yes"):
        return print("Not sent.")
    launch(ip, LOADER, loader_file().read_bytes())
    print(f"Sent. Wait for its message on the PS5, then open GTA VI. Afterwards: {CMD} --log")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nStopped. Run it again to go on.")
    except (Problem, ftplib.Error, OSError, EOFError) as e:
        sys.exit(f"\n{e}")
