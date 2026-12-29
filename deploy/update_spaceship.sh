#!/bin/bash
# Updates www.letstravels.com on Spaceship (cPanel) to the release below.
#
# Run it in the cPanel Terminal:
#   curl -fsSL https://raw.githubusercontent.com/shooriya47/travel-tour/main/deploy/update_spaceship.sh | bash
#
# To also put the opening visa rates online (see load_visa_rates.py; countries with a rate are left alone):
#   curl -fsSL https://raw.githubusercontent.com/shooriya47/travel-tour/main/deploy/update_spaceship.sh | LTT_RATES=yes bash
#
# It backs up the code and database first, never touches .env or uploads, stops before
# changing anything if the server's code was edited by hand, checks the live site
# afterwards, and puts the old version back by itself if that check fails.

RELEASE="331fa3900650ab3d25871a15c4e492dc00742f53"
# Versions the server may be on now, oldest first. A file that matches one of them was not edited by hand.
BASELINES="cb875ace167c41d238f2f025c2ad0c8909cf6ada 729b90574118e505da1bfee083d2797902792969"

main() {
  local home="${LTT_HOME:-$HOME}" found=() ht root
  while IFS= read -r ht; do
    root=$(sed -n 's/^[[:space:]]*PassengerAppRoot[[:space:]]*"\{0,1\}\([^"]*\)"\{0,1\}[[:space:]]*$/\1/p' "$ht" | tr -d '\r' | head -1)
    [ -n "$root" ] && [ -f "$root/travel_config/settings.py" ] && [ -d "$root/lets_travel_core" ] && found+=("$ht")
  done < <(find "$home" -maxdepth 5 -name .htaccess -not -path "*/virtualenv/*" -not -path "*/letstravel-backups/*" 2>/dev/null)

  if [ "${#found[@]}" -ne 1 ]; then
    echo "RUK GAYA: website ka folder pakka nahi mila (${#found[@]} mile). Kuch nahi badla."
    printf '  %s\n' "${found[@]}"
    echo "Is screen ka screenshot Claude ko bhej dein."
    return 1
  fi
  ht="${found[0]}"
  root=$(sed -n 's/^[[:space:]]*PassengerAppRoot[[:space:]]*"\{0,1\}\([^"]*\)"\{0,1\}[[:space:]]*$/\1/p' "$ht" | tr -d '\r' | head -1)
  local python
  python=$(sed -n 's/^[[:space:]]*PassengerPython[[:space:]]*"\{0,1\}\([^"]*\)"\{0,1\}[[:space:]]*$/\1/p' "$ht" | tr -d '\r' | head -1)
  if [ ! -x "$python" ]; then
    echo "RUK GAYA: Python app nahi mili. Kuch nahi badla. Screenshot Claude ko bhej dein."
    return 1
  fi
  # The activate script also loads the environment variables set in Setup Python App
  # shellcheck disable=SC1091
  [ -f "$(dirname "$python")/activate" ] && source "$(dirname "$python")/activate"

  local work
  work=$(mktemp -d) || return 1
  write_updater > "$work/updater.py"
  "$python" "$work/updater.py" "$home" "$root" "$(dirname "$ht")" "$python" "$work" "$RELEASE" "$BASELINES"
  local result=$?
  rm -rf -- "$work"
  return $result
}

write_updater() {
cat <<'PYTHON'
import datetime
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time
from pathlib import Path

HOME, ROOT, DOCROOT, PYTHON, WORK = (Path(value) for value in sys.argv[1:6])
RELEASE, BASELINES = sys.argv[6], sys.argv[7].split()
SITE = os.environ.get("LTT_SITE", "https://www.letstravels.com").rstrip("/")
SOURCE = "https://codeload.github.com/shooriya47/travel-tour/tar.gz/"
STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
BACKUP = HOME / "letstravel-backups" / STAMP
SETTINGS = "travel_config/settings.py"
TEXT = {".py", ".html", ".css", ".js", ".txt", ".md", ".json"}
MARKER = b"logo-wide-dark-bg.webp"
PAGES = ["/", "/destinations/", "/destinations/hunza/", "/countries/", "/flights/", "/visas/", "/hotels/",
         "/umrah/", "/esims/", "/b2b/", "/tour-packages/", "/plan-your-trip/", "/privacy-policy/",
         "/terms-and-conditions/"]
ASSETS = ["style.css", "header.css", "destination_catalogue.css", "visa.css", "main.js"]

RUNNER = WORK / "runner.py"
RUNNER.write_text('''
import json, os, runpy, sys
root = sys.argv[1]
os.chdir(root)
sys.path.insert(0, root)
if os.path.exists("passenger_wsgi.py"):
    runpy.run_path("passenger_wsgi.py")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "travel_config.settings")
import django
django.setup()
if sys.argv[2] == "--info":
    from django.conf import settings
    from lets_travel_core.models import Destination
    db = settings.DATABASES["default"]
    print("INFO" + json.dumps({"production": settings.IS_PRODUCTION, "engine": db["ENGINE"].split(".")[-1],
          "database": str(db["NAME"]) if "sqlite" in db["ENGINE"] else "", "static_root": str(settings.STATIC_ROOT),
          "destinations": Destination.objects.count()}))
else:
    from django.core.management import execute_from_command_line
    execute_from_command_line(["manage.py"] + sys.argv[2:])
''')


class Stop(Exception):
    pass


def say(text):
    print(text, flush=True)


def django(*args):
    done = subprocess.run([str(PYTHON), str(RUNNER), str(ROOT), *args], capture_output=True, text=True, cwd=ROOT)
    if done.returncode:
        raise Stop(f"'{args[0]}' nahi chala:\n" + "\n".join((done.stdout + done.stderr).strip().splitlines()[-12:]))
    return done.stdout


def fetch(path):
    out = WORK / "page"
    done = subprocess.run(["curl", "-sS", "-L", "--max-time", "40", "-H", "Cache-Control: no-cache", "-A",
                           "LetsTravelUpdateCheck/1.0", "-o", str(out), "-w", "%{http_code}", SITE + path],
                          capture_output=True, text=True)
    body = out.read_bytes() if out.exists() else b""
    out.unlink(missing_ok=True)
    return done.stdout.strip(), body


def download(commit):
    archive, folder = WORK / f"{commit}.tar.gz", WORK / commit
    if subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", str(archive), SOURCE + commit]).returncode:
        raise Stop("GitHub se nayi files download nahi hui.")
    folder.mkdir()
    with tarfile.open(archive) as tar:
        tar.extractall(folder, filter="data")
    return next(folder.iterdir())


def content(path):
    if not path.is_file():
        return None
    data = path.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.suffix in TEXT else data


def listing(tree):
    return {str(p.relative_to(tree)) for p in tree.rglob("*") if p.is_file()}


def wanted(name):
    return not (name.startswith(("docs/", "deploy/", ".")) or name in ("vercel.json", "db.sqlite3")
                or Path(name).name.startswith("test"))


def put(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".new")
    shutil.copyfile(source, temporary)
    os.chmod(temporary, 0o644)
    os.replace(temporary, target)


def restart():
    (ROOT / "tmp").mkdir(exist_ok=True)
    (ROOT / "tmp" / "restart.txt").touch()
    if shutil.which("cloudlinux-selector"):
        subprocess.run(["cloudlinux-selector", "restart", "--json", "--interpreter", "python", "--app-root",
                        os.path.relpath(ROOT, HOME)], capture_output=True)


def publish_static(static_root):
    """Collect static files, and copy them where the web server reads them if that is a separate folder."""
    django("collectstatic", "--noinput")
    served = DOCROOT / "static"
    if (served / "lets_travel_core").is_dir() and served.resolve() != static_root.resolve():
        keep = BACKUP / "served-static"
        for item in (static_root / "lets_travel_core").rglob("*"):
            if item.is_file():
                target = served / item.relative_to(static_root)
                if content(target) != content(item):
                    if target.is_file() and not (keep / item.relative_to(static_root)).exists():
                        (keep / item.relative_to(static_root)).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(target, keep / item.relative_to(static_root))
                    put(item, target)


def live_problems(release):
    problems = []
    for path in PAGES:
        code, body = fetch(path)
        if code != "200" or (path == "/" and MARKER not in body):
            problems.append(f"{path} ({code})")
    for name in ASSETS:
        code, body = fetch(f"/static/lets_travel_core/{name}?check={STAMP}")
        expected = content(release / "lets_travel_core/static/lets_travel_core" / name)
        if code != "200" or body.replace(b"\r\n", b"\n") != expected:
            problems.append(f"{name} ({code})")
    return problems


def update():
    say("1/6  Website dekh rahi hoon...")
    info = json.loads(next(line[4:] for line in django("--info").splitlines() if line.startswith("INFO")))
    say(f"     Folder: {ROOT}")
    say(f"     Database: {info['engine']}, destinations: {info['destinations']}, production: {info['production']}")
    reachable = fetch("/")[0] == "200"

    release, baselines = download(RELEASE), [download(commit) for commit in BASELINES]
    names = sorted(filter(wanted, listing(release)))
    # The version the server is on now is the one most of its files match
    current = max(baselines, key=lambda tree: sum(content(ROOT / name) == content(tree / name) for name in names))
    changed, edited, keep_settings = [], [], False
    for name in names:
        new, old, live = content(release / name), content(current / name), content(ROOT / name)
        known = [content(baseline / name) for baseline in baselines]
        if live == new or (live is None and new == old):
            continue
        if live is None or live in known:
            changed.append(name)
        elif name == SETTINGS:
            keep_settings = True  # hosting-specific settings stay; the new version does not need changes there
        elif new != old:
            edited.append(name)  # a hand-edited file that this release does not change is simply left alone
    if edited and os.environ.get("LTT_FORCE") != "1":
        raise Stop("In files mein server par alag se tabdeeli hui hai, is liye main ne unhein nahi chhera:\n  "
                   + "\n  ".join(edited))
    changed += edited
    say(f"     Badalne wali files: {len(changed)}" + (" (server ki settings.py wahi rahegi)" if keep_settings else ""))

    say("2/6  Backup bana rahi hoon...")
    BACKUP.mkdir(parents=True)
    os.chmod(BACKUP.parent, 0o700)
    skip = {"staticfiles", "tmp", ".git", "__pycache__", "node_modules"}
    with tarfile.open(BACKUP / "website.tar.gz", "w:gz") as tar:
        tar.add(ROOT, arcname=ROOT.name, filter=lambda item: None if skip & set(Path(item.name).parts) else item)
    if info["database"]:
        with sqlite3.connect(ROOT / info["database"]) as live_db, sqlite3.connect(BACKUP / "database.sqlite3") as copy:
            live_db.backup(copy)
    django("dumpdata", "--natural-foreign", "--natural-primary", "-e", "contenttypes", "-e", "auth.permission",
           "-e", "sessions", "--output", str(BACKUP / "database.json"))
    for item in BACKUP.iterdir():
        os.chmod(item, 0o600)
    added = [name for name in changed if not (ROOT / name).exists()]
    for name in changed:
        if name not in added:
            (BACKUP / "old" / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, BACKUP / "old" / name)
    say(f"     {BACKUP}")

    static_root = Path(info["static_root"])
    try:
        say("3/6  Nayi files laga rahi hoon...")
        for name in changed:
            put(release / name, ROOT / name)
        say("4/6  Database aur design files tayyar kar rahi hoon...")
        django("check")
        django("migrate", "--noinput")
        publish_static(static_root)
        say("5/6  Website restart kar ke check kar rahi hoon (1-2 minute)...")
        restart()
        if reachable:
            problems = ["pehli koshish"]
            for _ in range(8):
                time.sleep(int(os.environ.get("LTT_WAIT", "8")))
                problems = live_problems(release)
                if not problems:
                    break
            if problems:
                raise Stop("Live site par yeh theek nahi chala: " + ", ".join(problems))
        else:
            say("     Server apni site khud nahi khol pata, is liye browser mein check karna hoga.")
    except BaseException as error:
        say("\nMasla aaya, purani website wapas laga rahi hoon...")
        for name in changed:
            if name in added:
                (ROOT / name).unlink(missing_ok=True)
            else:
                shutil.copy2(BACKUP / "old" / name, ROOT / name)
                os.utime(ROOT / name)  # newer than the collected copy, so collectstatic replaces it
        kept = BACKUP / "served-static"
        if kept.is_dir():
            for item in kept.rglob("*"):
                if item.is_file():
                    shutil.copy2(item, DOCROOT / "static" / item.relative_to(kept))
        try:
            django("collectstatic", "--noinput")
        except Stop:
            pass
        restart()
        raise Stop(f"{error}\n\nPURANI WEBSITE WAPAS LAG GAYI HAI.")

    say("6/6  Visa list aur destinations ka text laga rahi hoon...")
    commands = [("load_visa_countries", "--apply", "--only-when-empty", "--refresh"), ("refresh_destination_copy", "--apply")]
    if os.environ.get("LTT_RATES") == "yes":
        commands.append(("load_visa_rates", "--apply"))
    for command in commands:
        try:
            say("     " + django(*command).strip().splitlines()[-1])
        except Stop as error:
            say(f"     Yeh hissa nahi chala, baqi site theek hai. {error}")
    restart()
    say(f"\nHO GAYA! Nayi website live hai: {SITE}")
    say(f"Backup: {BACKUP}")


try:
    update()
except Stop as error:
    say(f"\nRUK GAYA: {error}\n\nIs screen ka screenshot Claude ko bhej dein.")
    sys.exit(1)
PYTHON
}

main </dev/null
