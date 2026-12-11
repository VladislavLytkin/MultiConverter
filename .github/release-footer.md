
---

## Download

| System | File | How to install |
|---|---|---|
| **Windows 10/11** (64-bit) | `MultiConverter-…-windows-x64-setup.exe` | Run it. If SmartScreen says “Windows protected your PC”, click **More info → Run anyway** (the app is not signed with a paid certificate). |
| Windows, no install | `MultiConverter-…-windows-x64-portable.zip` | Unzip anywhere and run `MultiConverter.exe`. |
| **macOS**, Apple Silicon (M1–M4) | `MultiConverter-…-macos-arm64.dmg` | Open, drag MultiConverter to Applications. First launch: see below. |
| macOS, Intel | `MultiConverter-…-macos-x86_64.dmg` | Same as above. |
| **Ubuntu 22.04+ / Debian 12+ / Mint 21+** | `multiconverter_…_amd64.deb` | `sudo apt install ./multiconverter_*_amd64.deb` |
| **Other Linux** (x86_64, glibc 2.35+: Fedora 36+, openSUSE, Arch…) | `MultiConverter-…-x86_64.AppImage` | `chmod +x MultiConverter-*.AppImage` and run it. Without FUSE: add `--appimage-extract-and-run`. |
| Linux, per-user | `MultiConverter-…-linux-x86_64.tar.gz` | Unpack and run `./install.sh` (no sudo). |

**macOS first launch.** The app is not notarized by Apple, so macOS blocks the first start.
Open it once, then go to **System Settings → Privacy & Security** and click **Open Anyway**.
Or run in Terminal: `xattr -dr com.apple.quarantine /Applications/MultiConverter.app`

**Needed for PDF from code, notebooks and Markdown:** Google Chrome, Microsoft Edge or Chromium
(Edge is already part of Windows). **For Word/Excel/PowerPoint:** Microsoft Office on Windows,
or [LibreOffice](https://www.libreoffice.org/) on any system.

Verify a download: `sha256sum -c SHA256SUMS.txt --ignore-missing` (Linux) or
`shasum -a 256 -c SHA256SUMS.txt --ignore-missing` (macOS).
