"""Make the compiled firmware files for the Pico.

Usage:
    python tools/build_firmware.py [--mpy-cross <program>] [--out <folder>] [--version <text>] [--zip]

Examples:
    python tools/build_firmware.py
    python tools/build_firmware.py --version v1.0.1 --zip

MicroPython can compile a .py file on the Pico at each start. It can also
load a file that a computer compiled before: a .mpy file. The compiled files
are smaller, so the Pico has more flash space for readings. The Pico also
does no compile at the start, so the start needs less RAM.

The script makes the folder build/firmware:
    pico/               all files of this folder go to the Pico
        main.py         two lines: it starts the firmware
        gauge.mpy       firmware/main.py, compiled
        web.mpy, printouts.mpy, microdot.mpy, captive_portal.mpy
        dashboard.html, settings.html
    config.example.json, README.md, LICENSE, LICENSE-microdot.txt
    build-info.txt      the versions, and a checksum of each file

The script needs mpy-cross, the compiler of MicroPython. The compiler and
the MicroPython on the Pico must have the same version: a different version
can refuse the files. So the script stops if mpy-cross is not the version in
MICROPYTHON below. It looks for mpy-cross in this sequence:
    1. the program that --mpy-cross gives, or the MPY_CROSS setting of the
       environment. A file with the ending .py is run with this Python.
    2. a program with the name mpy-cross on the PATH
    3. the Python package mpy_cross

The script changes no file in firmware/.
"""
import argparse
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import zipfile

MICROPYTHON = "1.28.0"      # the MicroPython version on the Pico. firmware/README.md gives the same version.

# source file in firmware/ -> compiled file on the Pico
MODULES = (
    ("main.py", "gauge.mpy"),
    ("web.py", "web.mpy"),
    ("printouts.py", "printouts.mpy"),
    ("microdot.py", "microdot.mpy"),
    ("captive_portal.py", "captive_portal.mpy"),
)
PAGES = ("dashboard.html", "settings.html")
# The start file. The Pico runs main.py at power-on, and only as a source file.
LAUNCHER = "import gauge\ngauge.start()\n"
INFO = "build-info.txt"
ZIP_NAME = "troxler-gauge-interface-firmware"

BLOCK = 4096        # one block of the flash file system of the Pico
INLINE_MAX = 512    # a file of this size or less needs no block of its own


def flash_bytes(size):
    """The flash space of a file on the Pico (LittleFS). See _file_blocks() in firmware/main.py."""
    if size <= INLINE_MAX:
        return 0
    m = (size + BLOCK - 1) // BLOCK
    if m * BLOCK - 8 * (m - 1) + 4 * bin(m - 1).count("1") < size:
        m += 1
    return m * BLOCK


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def find_mpy_cross(given):
    """The command that runs mpy-cross, as a list."""
    given = given or os.environ.get("MPY_CROSS")
    if given:
        if not os.path.isfile(given):
            raise SystemExit("mpy-cross: no file %s" % given)
        return [sys.executable, given] if given.lower().endswith(".py") else [given]
    found = shutil.which("mpy-cross")
    if found:
        return [found]
    if importlib.util.find_spec("mpy_cross") is not None:
        return [sys.executable, "-m", "mpy_cross"]
    raise SystemExit(
        "mpy-cross is not on this computer.\n"
        "It is the compiler of MicroPython, and it must be version %s.\n"
        "Give its place with --mpy-cross <program>." % MICROPYTHON)


def check_version(command):
    """Stop if mpy-cross is not the MicroPython version of the Pico. Gives its version line."""
    try:
        done = subprocess.run(command + ["--version"], capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SystemExit("mpy-cross did not run: %s" % e)
    line = (done.stdout + done.stderr).strip().split("\n")[0].strip()
    if done.returncode != 0 or not re.search(r"MicroPython v%s(;|\s|$)" % re.escape(MICROPYTHON), line):
        raise SystemExit("mpy-cross must be MicroPython v%s. This one answers: %s" % (MICROPYTHON, line or "(nothing)"))
    return line


def clear(out):
    """Remove an old build folder. Only a folder that this script made is removed."""
    if not os.path.exists(out):
        return
    if not os.path.isdir(out):
        raise SystemExit("%s is not a folder." % out)
    if os.listdir(out) and not os.path.isfile(os.path.join(out, INFO)):
        raise SystemExit("%s has files, and this script did not make it. Give an empty folder with --out." % out)
    shutil.rmtree(out)


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description="Make the compiled firmware files for the Pico.")
    parser.add_argument("--mpy-cross", help="the mpy-cross program of MicroPython v%s" % MICROPYTHON)
    parser.add_argument("--out", default=os.path.join(root, "build", "firmware"), help="the folder to make (default: build/firmware)")
    parser.add_argument("--version", default="", help="the firmware version for build-info.txt and the name of the zip file")
    parser.add_argument("--zip", action="store_true", help="also make a zip file of the folder, beside it")
    args = parser.parse_args()

    source = os.path.join(root, "firmware")
    out = os.path.abspath(args.out)
    pico = os.path.join(out, "pico")
    command = find_mpy_cross(args.mpy_cross)
    compiler = check_version(command)
    clear(out)
    os.makedirs(pico)

    rows = []       # (file on the Pico, its bytes, source file, its bytes)
    for name, target in MODULES:
        src = os.path.join(source, name)
        dst = os.path.join(pico, target)
        # -s: the file name that an error message of the Pico shows for this code
        done = subprocess.run(command + ["-s", "firmware/" + name, "-o", dst, src], capture_output=True, text=True)
        if done.returncode != 0 or not os.path.isfile(dst):
            raise SystemExit("mpy-cross failed for %s:\n%s" % (name, (done.stdout + done.stderr).strip()))
        with open(dst, "rb") as f:
            head = f.read(2)
        if head != b"M\x06":
            raise SystemExit("%s is not a .mpy file of version 6." % target)
        rows.append((target, os.path.getsize(dst), name, os.path.getsize(src)))
    with open(os.path.join(pico, "main.py"), "w", encoding="ascii", newline="\n") as f:
        f.write(LAUNCHER)
    rows.insert(0, ("main.py", len(LAUNCHER), "", 0))
    for name in PAGES:
        shutil.copyfile(os.path.join(source, name), os.path.join(pico, name))
        size = os.path.getsize(os.path.join(pico, name))
        rows.append((name, size, name, size))
    for src, name in ((os.path.join(source, "config.example.json"), "config.example.json"),
                      (os.path.join(source, "README.md"), "README.md"),
                      (os.path.join(source, "LICENSE-microdot.txt"), "LICENSE-microdot.txt"),
                      (os.path.join(root, "LICENSE"), "LICENSE")):
        shutil.copyfile(src, os.path.join(out, name))

    info = ["Troxler gauge interface: compiled firmware files",
            "firmware version: " + (args.version or "(not given)"),
            "for MicroPython v%s on the Raspberry Pi Pico W" % MICROPYTHON,
            "compiler: " + compiler,
            "",
            "Copy all files of the folder pico to the Pico. firmware/README.md has the steps.",
            "",
            "SHA-256 of each file on the Pico:"]
    info += ["  %s  %s" % (sha256(os.path.join(pico, row[0])), row[0]) for row in rows]
    info += ["", "SHA-256 of each source file:"]
    info += ["  %s  firmware/%s" % (sha256(os.path.join(source, name)), name) for name, target in MODULES]
    with open(os.path.join(out, INFO), "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(info) + "\n")

    print("compiler: " + compiler)
    print("%-22s %9s %9s   %-20s %9s %9s" % ("file on the Pico", "bytes", "flash", "source file", "bytes", "flash"))
    new = old = 0
    for target, size, name, size0 in rows:
        new += flash_bytes(size)
        old += flash_bytes(size0)
        print("%-22s %9d %6d KB   %-20s %9s %9s"
              % (target, size, flash_bytes(size) // 1024, name, size0 or "", ("%6d KB" % (flash_bytes(size0) // 1024)) if size0 else ""))
    print("%-22s %9s %6d KB   %-20s %9s %6d KB" % ("flash space in all", "", new // 1024, "", "", old // 1024))
    print("made " + out)

    if args.zip:
        name = ZIP_NAME + ("-" + args.version if args.version else "") + ".zip"
        path = os.path.join(os.path.dirname(out), name)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for folder, folders, files in os.walk(out):
                folders.sort()
                for item in sorted(files):
                    full = os.path.join(folder, item)
                    z.write(full, os.path.relpath(full, out).replace(os.sep, "/"))
        print("made " + path)


if __name__ == "__main__":
    main()
