"""Build MultiConverter release packages for the current OS.

    python installer/build_release.py            # build + package into ./release
    python installer/build_release.py --no-test  # skip the smoke test of the built app

Produces in ./release (VERSION is taken from multiconverter/__init__.py):
  Windows  MultiConverter-VERSION-windows-x64-setup.exe     Inno Setup installer
           MultiConverter-VERSION-windows-x64-portable.zip  unpack and run, no install
  macOS    MultiConverter-VERSION-macos-arm64.dmg / -macos-x86_64.dmg
  Linux    multiconverter_VERSION_amd64.deb                  Debian, Ubuntu, Mint
           MultiConverter-VERSION-x86_64.AppImage            any distribution
           MultiConverter-VERSION-linux-x86_64.tar.gz        per-user install.sh, no sudo

Used by .github/workflows/release.yml; runs the same way on a developer machine.
Needs the packages from requirements.txt (incl. PySide6-WebEngine) plus: pyinstaller; on macOS dmgbuild;
on Windows Inno Setup 6+ (ISCC.exe); on Linux dpkg-deb and network access for appimagetool.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "installer"
BUILD = ROOT / "build" / "release"
OUT = ROOT / "release"

APP = "MultiConverter"
BUNDLE_ID = "io.github.vladislavlytkin.MultiConverter"
AUTHOR = "Vladislav"
HOMEPAGE = "https://github.com/VladislavLytkin/MultiConverter"
SUMMARY = "Local file converter: code, notebooks, documents and images to PDF and more"

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

# Pinned release + checksum: the build refuses a tool that does not match.
APPIMAGETOOL_VERSION = "1.9.1"
APPIMAGETOOL_URL = (f"https://github.com/AppImage/appimagetool/releases/download/"
                    f"{APPIMAGETOOL_VERSION}/appimagetool-x86_64.AppImage")
# Expected checksum, e.g. "sha256:ab12…" as GitHub reports it for the release asset.
# The release workflow reads it from the GitHub API; locally pass it via the environment.
APPIMAGETOOL_SHA256 = os.environ.get("APPIMAGETOOL_SHA256", "")


def log(msg: str) -> None:
    print(f"==> {msg}", flush=True)


def _resolve_program(prog) -> str:
    """Absolute path of an existing executable: either a path we computed or a tool on PATH."""
    p = Path(prog)
    found = str(p) if p.is_absolute() else shutil.which(str(prog))
    if not found or not Path(found).is_file() or not os.access(found, os.X_OK):
        raise SystemExit(f"program not found or not executable: {prog}")
    if IS_WIN and Path(found).suffix.lower() in {".bat", ".cmd"}:
        raise SystemExit(f"refusing to run a batch file through cmd.exe: {found}")
    return found


def run(cmd: list, **kw) -> None:
    """Run a build tool. Arguments are a list and never go through a shell; the program is
    resolved to an absolute executable path first. Every command comes from this script
    (repository paths and fixed tool names), not from user input."""
    args = [_resolve_program(cmd[0]), *(str(c) for c in cmd[1:])]
    print("    $ " + " ".join(args), flush=True)
    kw.pop("shell", None)
    # Audited: fixed argument list, shell=False, program validated above.
    subprocess.run(args, check=True, shell=False, **kw)  # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit


def version() -> str:
    text = (ROOT / "multiconverter" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'__version__\s*=\s*"([^"]+)"', text).group(1)


def arch() -> str:
    m = platform.machine().lower()
    return {"amd64": "x86_64", "x64": "x86_64", "aarch64": "arm64"}.get(m, m)


# ------------------------------------------------------------------ PyInstaller
def pyinstaller(ver: str) -> Path:
    """Build the app folder (onedir). Returns the folder (Windows/Linux) or the .app (macOS)."""
    dist, work = BUILD / "dist", BUILD / "work"
    shutil.rmtree(dist, ignore_errors=True)
    sep = ";" if IS_WIN else ":"
    licenses = work / "licenses"
    run([sys.executable, INSTALLER / "collect_licenses.py", licenses])
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
           "--name", APP,
           "--add-data", f"{ROOT / 'assets'}{sep}assets",
           "--add-data", f"{licenses}{sep}licenses",
           "--collect-submodules", "markdown", "--collect-submodules", "pygments",
           "--collect-all", "pypdfium2", "--collect-all", "pypdfium2_raw",
           "--exclude-module", "tkinter",
           # Qt WebEngine pulls in the whole QML/Quick stack (3D, charts, multimedia…, ~250 MB);
           # the renderer only needs QtWebEngineCore + QtWebEngineWidgets.
           *[a for m in EXCLUDED_QT for a in ("--exclude-module", m)],
           "--workpath", work, "--specpath", work, "--distpath", dist]
    if IS_WIN:
        run([sys.executable, INSTALLER / "make_version.py", work])
        cmd += ["--icon", ROOT / "assets" / "icon.ico",
                "--version-file", work / "version_info.txt",
                "--hidden-import", "win32timezone"]
    elif IS_MAC:
        # PySide6 for macOS is universal2: keep only this runner's CPU (halves the Chromium size)
        cmd += ["--icon", ROOT / "assets" / "icon-mac.png", "--osx-bundle-identifier", BUNDLE_ID,
                "--target-arch", arch()]
    else:
        cmd += ["--icon", ROOT / "assets" / "icon.png"]
    log(f"PyInstaller {ver}")
    run(cmd + [ROOT / "app.py"])
    app = dist / (f"{APP}.app" if IS_MAC else APP)
    prune_webengine_locales(app)
    return app


EXCLUDED_QT = ["PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
               "PySide6.QtOpenGL", "PySide6.QtPositioning"]
KEEP_LOCALES = {"en-US.pak", "ru.pak"}


def prune_webengine_locales(app: Path) -> None:
    """Chromium ships its internal UI strings in ~80 languages (~40 MB). Keep English and
    Russian; for any other system language Chromium falls back to English."""
    removed = 0
    for pak in app.rglob("*.pak"):
        if pak.parent.name == "qtwebengine_locales" and pak.name not in KEEP_LOCALES:
            removed += pak.stat().st_size
            pak.unlink()
    log(f"Removed Chromium UI translations: {removed / 1e6:.0f} MB")


def executable(app: Path) -> Path:
    if IS_MAC:
        return app / "Contents" / "MacOS" / APP
    return app / (f"{APP}.exe" if IS_WIN else APP)


def smoke_test(app: Path) -> None:
    """Run the built program in CLI mode: it must start, convert code to HTML and print code
    and Markdown with a formula to PDF with the bundled Chromium (no browser on the system)."""
    log("Smoke test of the built app")
    exe = executable(app)
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "hello.py"
        src.write_text('print("Привет, MultiConverter")\n', encoding="utf-8")
        md = Path(tmp) / "notes.md"
        md.write_text("# Smoke\n\n$$\\int_0^1 x^2\\,dx = \\frac{1}{3}$$\n", encoding="utf-8")
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
        run([exe, "--cli", "--engines"], env=env, timeout=180)
        run([exe, "--cli", src, "-t", "html", "-o", tmp, "--overwrite"], env=env, timeout=180)
        out = Path(tmp) / "hello.html"
        if not out.exists() or "MultiConverter" not in out.read_text(encoding="utf-8"):
            raise SystemExit("smoke test failed: hello.html was not produced")
        run([exe, "--cli", src, md, "-t", "pdf", "-o", tmp, "--overwrite"], env=env, timeout=600)
        for name in ("hello.pdf", "notes.pdf"):
            pdf = Path(tmp) / name
            if not pdf.exists() or pdf.stat().st_size < 5000 or not pdf.read_bytes().startswith(b"%PDF"):
                raise SystemExit(f"smoke test failed: {name} was not produced by the built-in Chromium")
    log("Smoke test passed")


# ------------------------------------------------------------------ Windows
def find_iscc() -> str:
    found = shutil.which("ISCC.exe") or shutil.which("iscc")
    if found:
        return found
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")):
        for name in ("Inno Setup 7", "Inno Setup 6"):
            p = Path(base or "") / name / "ISCC.exe"
            if base and p.exists():
                return str(p)
    raise SystemExit("ISCC.exe (Inno Setup) not found. Install it: choco install innosetup")


def package_windows(app: Path, ver: str) -> list[Path]:
    log("Windows installer (Inno Setup)")
    run([find_iscc(), "/Q", f"/DMyVersion={ver}", f"/DSourceDir={app}", f"/DOutDir={OUT}",
         f"/DOutBase={APP}-{ver}-windows-x64-setup", f"/DIconFile={ROOT / 'assets' / 'icon.ico'}",
         INSTALLER / "MultiConverter.iss"])
    setup = OUT / f"{APP}-{ver}-windows-x64-setup.exe"
    log("Windows portable zip")
    portable = OUT / f"{APP}-{ver}-windows-x64-portable.zip"
    with zipfile.ZipFile(portable, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(app.rglob("*")):
            if f.is_file():
                z.write(f, Path(APP) / f.relative_to(app))
    return [setup, portable]


# ------------------------------------------------------------------ macOS
def package_mac(app: Path, ver: str) -> list[Path]:
    plist = app / "Contents" / "Info.plist"
    log("Info.plist and ad-hoc signature")
    for key, kind, value in (
        ("CFBundleShortVersionString", "-string", ver),
        ("CFBundleVersion", "-string", ver),
        ("NSHumanReadableCopyright", "-string", f"Made by {AUTHOR}"),
        ("NSHighResolutionCapable", "-bool", "true"),
        ("CFBundleDocumentTypes", "-json",
         '[{"CFBundleTypeName":"Files and folders","CFBundleTypeRole":"Viewer",'
         '"LSHandlerRank":"Alternate","LSItemContentTypes":["public.item","public.folder"]}]'),
    ):
        run(["plutil", "-replace", key, kind, value, plist])
    # No Apple Developer ID: ad-hoc signature keeps the bundle consistent after the plist edits.
    run(["codesign", "--force", "--deep", "--sign", "-", app])

    dmg = OUT / f"{APP}-{ver}-macos-{arch()}.dmg"
    log(f"Disk image {dmg.name}")
    run([sys.executable, "-m", "dmgbuild", "-s", INSTALLER / "dmg_settings.py",
         "-D", f"app={app}", "-D", f"artwork={INSTALLER / 'artwork'}", APP, dmg])
    return [dmg]


# ------------------------------------------------------------------ Linux
DESKTOP = f"""[Desktop Entry]
Type=Application
Name={APP}
GenericName=File Converter
GenericName[ru]=Конвертер файлов
Comment=Convert code, notebooks, documents and images to PDF and other formats
Comment[ru]=Код, ноутбуки, документы и картинки в PDF и другие форматы
Exec=multiconverter %F
Icon=multiconverter
Terminal=false
Categories=Utility;Office;
StartupWMClass={APP}
Keywords=pdf;convert;converter;jupyter;markdown;heic;конвертер;
"""

METAINFO = f"""<?xml version="1.0" encoding="UTF-8"?>
<component type="desktop-application">
  <id>{BUNDLE_ID}</id>
  <metadata_license>CC0-1.0</metadata_license>
  <project_license>MIT</project_license>
  <name>{APP}</name>
  <summary>{SUMMARY}</summary>
  <developer id="io.github.vladislavlytkin"><name>{AUTHOR}</name></developer>
  <description>
    <p>MultiConverter is a local desktop converter. Nothing is uploaded anywhere.</p>
    <ul>
      <li>Source code (150+ languages), whole project folders and Jupyter notebooks to PDF</li>
      <li>Markdown with LaTeX/KaTeX formulas to PDF</li>
      <li>Word, Excel and PowerPoint documents via LibreOffice</li>
      <li>Images including HEIC; PDF compression and merging</li>
    </ul>
  </description>
  <launchable type="desktop-id">multiconverter.desktop</launchable>
  <url type="homepage">{HOMEPAGE}</url>
  <url type="bugtracker">{HOMEPAGE}/issues</url>
  <content_rating type="oars-1.1"/>
  <releases><release version="@VERSION@"/></releases>
</component>
"""


# Runtime libraries for the Qt "xcb" (X11) platform plugin and the rest of Qt that are taken from
# the system rather than bundled by PyInstaller. Names exist in Ubuntu 22.04-26.04 and Debian 12+.
DEB_DEPENDS = ", ".join([
    "libc6 (>= 2.35)", "libegl1", "libgl1", "libfontconfig1", "libfreetype6", "libdbus-1-3",
    "libglib2.0-0 | libglib2.0-0t64", "libxkbcommon0", "libxkbcommon-x11-0", "libx11-xcb1",
    "libxcb1", "libxcb-cursor0", "libxcb-icccm4", "libxcb-image0", "libxcb-keysyms1",
    "libxcb-randr0", "libxcb-render-util0", "libxcb-shape0", "libxcb-xfixes0",
    "libxcb-xinerama0", "libxcb-xkb1",
    # Qt WebEngine (built-in Chromium): graphics libraries PyInstaller never bundles
    "libdrm2", "libxcb-dri3-0",
])


def _install_icons(share: Path) -> None:
    from PIL import Image
    src = Image.open(ROOT / "assets" / "icon-mac.png")
    for size in (48, 64, 128, 256, 512):
        d = share / "icons" / "hicolor" / f"{size}x{size}" / "apps"
        d.mkdir(parents=True, exist_ok=True)
        src.resize((size, size), Image.LANCZOS).save(d / "multiconverter.png")


def _write_share(share: Path, ver: str) -> None:
    (share / "applications").mkdir(parents=True, exist_ok=True)
    (share / "applications" / "multiconverter.desktop").write_text(DESKTOP, encoding="utf-8")
    (share / "metainfo").mkdir(parents=True, exist_ok=True)
    (share / "metainfo" / f"{BUNDLE_ID}.metainfo.xml").write_text(
        METAINFO.replace("@VERSION@", ver), encoding="utf-8")
    _install_icons(share)


def _copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(src, dst, symlinks=True)


def package_deb(app: Path, ver: str) -> Path:
    log("Debian/Ubuntu package (.deb)")
    root = BUILD / "deb"
    shutil.rmtree(root, ignore_errors=True)
    _copy_tree(app, root / "opt" / "multiconverter")
    (root / "usr" / "bin").mkdir(parents=True)
    os.symlink("/opt/multiconverter/MultiConverter", root / "usr" / "bin" / "multiconverter")
    _write_share(root / "usr" / "share", ver)
    doc = root / "usr" / "share" / "doc" / "multiconverter"
    doc.mkdir(parents=True)
    shutil.copy(ROOT / "LICENSE", doc / "copyright")
    shutil.copy(ROOT / "THIRD_PARTY_NOTICES.md", doc / "THIRD_PARTY_NOTICES.md")
    size_kb = sum(f.stat().st_size for f in root.rglob("*") if f.is_file() and not f.is_symlink()) // 1024
    (root / "DEBIAN").mkdir()
    (root / "DEBIAN" / "control").write_text(
        f"Package: multiconverter\n"
        f"Version: {ver}\n"
        f"Section: utils\n"
        f"Priority: optional\n"
        f"Architecture: amd64\n"
        f"Maintainer: {AUTHOR} <noreply@github.com>\n"
        f"Installed-Size: {size_kb}\n"
        f"Depends: {DEB_DEPENDS}\n"
        f"Recommends: libreoffice-writer\n"
        f"Suggests: libreoffice-calc, libreoffice-impress\n"
        f"Homepage: {HOMEPAGE}\n"
        f"Description: {SUMMARY}\n"
        f" MultiConverter turns source code, project folders, Jupyter notebooks,\n"
        f" Markdown (with formulas), office documents and images into PDF and other\n"
        f" formats. It also compresses and merges PDF files. Everything runs locally.\n",
        encoding="utf-8")
    for d in [root, *root.rglob("*")]:
        if d.is_dir():
            d.chmod(0o755)
    deb = OUT / f"multiconverter_{ver}_amd64.deb"
    run(["dpkg-deb", "--build", "--root-owner-group", "-Zxz", root, deb])
    return deb


def _appimagetool() -> Path:
    expected = APPIMAGETOOL_SHA256.lower().removeprefix("sha256:").strip()
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise SystemExit("APPIMAGETOOL_SHA256 is not set: refusing to run an unverified download. "
                         "Set it to the release asset's sha256, or build with --skip appimage.")
    tool = BUILD / f"appimagetool-{APPIMAGETOOL_VERSION}-x86_64.AppImage"
    if not tool.exists():
        log(f"Downloading appimagetool {APPIMAGETOOL_VERSION}")
        part = tool.with_suffix(".part")
        urllib.request.urlretrieve(APPIMAGETOOL_URL, part)
        got = hashlib.sha256(part.read_bytes()).hexdigest()
        if got != expected:
            part.unlink()
            raise SystemExit(f"appimagetool checksum mismatch: expected {expected}, got {got}")
        part.replace(tool)
        tool.chmod(0o755)
    return tool


def package_appimage(app: Path, ver: str) -> Path:
    log("AppImage")
    appdir = BUILD / f"{APP}.AppDir"
    shutil.rmtree(appdir, ignore_errors=True)
    _copy_tree(app, appdir / "usr" / "lib" / "multiconverter")
    (appdir / "usr" / "bin").mkdir(parents=True)
    os.symlink("../lib/multiconverter/MultiConverter", appdir / "usr" / "bin" / "multiconverter")
    _write_share(appdir / "usr" / "share", ver)
    shutil.copy(appdir / "usr/share/applications/multiconverter.desktop", appdir / "multiconverter.desktop")
    shutil.copy(appdir / "usr/share/icons/hicolor/256x256/apps/multiconverter.png", appdir / "multiconverter.png")
    os.symlink("multiconverter.png", appdir / ".DirIcon")
    apprun = appdir / "AppRun"
    apprun.write_text('#!/bin/sh\nHERE="$(dirname "$(readlink -f "$0")")"\n'
                      'exec "$HERE/usr/lib/multiconverter/MultiConverter" "$@"\n', encoding="utf-8")
    apprun.chmod(0o755)
    image = OUT / f"{APP}-{ver}-x86_64.AppImage"
    env = {**os.environ, "ARCH": "x86_64", "APPIMAGE_EXTRACT_AND_RUN": "1", "VERSION": ver}
    run([_appimagetool(), "--no-appstream", appdir, image], env=env)
    return image


def package_tarball(app: Path, ver: str) -> Path:
    log("Portable tar.gz with install.sh")
    name = f"{APP}-{ver}-linux-x86_64"
    tgz = OUT / f"{name}.tar.gz"
    with tarfile.open(tgz, "w:gz") as t:
        t.add(app, arcname=f"{name}/app")
        t.add(INSTALLER / "linux_install.sh", arcname=f"{name}/install.sh")
        t.add(ROOT / "assets" / "icon.png", arcname=f"{name}/icon.png")
        t.add(ROOT / "LICENSE", arcname=f"{name}/LICENSE")
    return tgz


# ------------------------------------------------------------------ main
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-test", action="store_true", help="skip the smoke test of the built app")
    ap.add_argument("--skip", action="append", default=[], choices=["appimage", "deb", "tarball"],
                    help="Linux: do not build this format (can be repeated)")
    a = ap.parse_args()

    ver = version()
    OUT.mkdir(exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    app = pyinstaller(ver)
    if not a.no_test:
        smoke_test(app)
    if IS_WIN:
        files = package_windows(app, ver)
    elif IS_MAC:
        files = package_mac(app, ver)
    elif IS_LINUX:
        steps = {"deb": package_deb, "appimage": package_appimage, "tarball": package_tarball}
        files = [fn(app, ver) for name, fn in steps.items() if name not in a.skip]
    else:
        raise SystemExit(f"unsupported platform: {sys.platform}")
    log("Done:")
    for f in files:
        print(f"    {f.name}  ({f.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
