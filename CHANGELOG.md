# Changelog

All notable changes to MultiConverter are listed here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.4.0] - 2026-12-14

First public release with ready-made installers.

### Changed
- **No browser needed anymore.** PDF from code, project folders, Markdown, notebooks, HTML
  and SVG is printed by a built-in Chromium (Qt WebEngine) that ships with the app.
  Edge, Chrome, Chromium or Brave are no longer required (on macOS PDF used to need Chrome).
- HEIC photos are read with pi-heif instead of pillow-heif: no GPL x265 encoder in the
  installers. AVIF is read by Pillow itself (11.3+).
- Smaller installers: the unused Qt QML/Quick stack and Chromium UI translations other than
  English and Russian are left out; macOS builds contain only their own CPU architecture.
- Requires Python 3.10+ and, for macOS builds, macOS 14 Sonoma or newer (Qt 6.12).

### Added
- Installers for every platform, built automatically by GitHub Actions:
  Windows setup (English/Russian wizard) and portable zip, macOS disk images for
  Apple Silicon and Intel, Linux `.deb`, AppImage and `.tar.gz`.
- `--version` option for the command line.
- Release builds use locked, hash-verified dependencies and GitHub Actions pinned to commits.
- Automated tests and checks on Windows, macOS and Linux for every change.
- MIT license, contribution guide, issue templates.
- PDF bookmarks from the document headings, also for whole project folders.
- License texts of all bundled components in the `licenses` folder inside the app.
- Local build scripts remove temporary files (~1 GB) and installers of older versions.

### Fixed
- PDF compression works with pypdf 7 (renamed deduplication options).

### Removed
- Browser detection and control (`MCONV_BROWSER`, websocket-client).

## [0.3.1] - 2026-12-09

### Added
- macOS support: works with Chrome, Edge, Chromium or Brave and LibreOffice;
  files can be dropped on the Dock icon.

### Fixed
- Clear messages when no suitable browser or LibreOffice is installed.

### Security
- The browser and LibreOffice executables are validated before they are started.
  Paths from `MCONV_BROWSER` / `MCONV_SOFFICE` must point to a real executable file;
  `.bat` / `.cmd` files are refused on Windows.

## [0.3.0] and earlier - 2026-12-05

Versions developed before the repository was published, released together as 0.3.0:

- Code, project folders and notebooks to PDF; Office documents via Microsoft Office;
  images; Explorer context menu (0.1).
- PDF compression and merging; Windows installer; light and dark themes (0.2).
- macOS and Linux support with LibreOffice; formulas via bundled KaTeX;
  HTML → PDF through DevTools, so large notebooks no longer fail with
  “exit code 0, no PDF” (0.3).

[Unreleased]: https://github.com/VladislavLytkin/MultiConverter/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/VladislavLytkin/MultiConverter/releases/tag/v0.4.0
