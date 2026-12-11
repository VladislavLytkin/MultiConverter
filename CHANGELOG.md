# Changelog

All notable changes to MultiConverter are listed here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.4.0] - 2026-12-10

First public release with ready-made installers.

### Added
- Installers for every platform, built automatically by GitHub Actions:
  Windows setup (English/Russian wizard) and portable zip, macOS disk images for
  Apple Silicon and Intel, Linux `.deb`, AppImage and `.tar.gz`.
- `--version` option for the command line.
- Release builds use locked, hash-verified dependencies and GitHub Actions pinned to commits.
- Automated tests and checks on Windows, macOS and Linux for every change.
- MIT license, contribution guide, issue templates.

### Fixed
- PDF compression works with pypdf 7 (renamed deduplication options).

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
