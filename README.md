# Aa Tweaker

Windows system font override tool — a "Matrix rain" themed tweaker that
replaces the system *Segoe UI* font across title bars, menus, message
boxes, tooltips, status bars and the desktop shell, with full backup /
restore.

- Dense Matrix-rain background: ~4,000 small glyphs rasterized once into a
  PhotoImage (fast even on slow machines) + falling bright heads with
  motion-blur streak lines.
- Overrides all six `WindowMetrics` logical fonts and writes
  `FontSubstitutes` registry mappings (admin required). Choose any installed
  font, size, weight and italic per section, or one font for all.
- One-click **Restore** rolls back to the exact prior registry state.
  Sign out / in afterwards for everything to render.
- Registry is wiped before every apply (stale substitutes + old backups) so
  backups are always accurate.
- The installer is a tiny bootstrapper: it downloads the app `.exe` from the
  GitHub Release at install time, keeping the installer ~1-2 MB.

Everything lives in a single file: **`font_changer.py`**.

## Build the app (Windows / Python 3.12+)

Requirements: `pyinstaller`, `pillow`.

```bat
pyinstaller --onefile --windowed --uac-admin --name FontChanger ^
    --icon assets\app.ico --add-data "assets\app.ico;." font_changer.py
```

Output: `dist\FontChanger.exe`.

## Release workflow (installer downloads the app)

1. Create a GitHub **Release** and upload `dist\FontChanger.exe` as its
   asset exactly named `FontChanger.exe`.
2. Set the `#define AppExeUrl` owner in `installer\Aa Tweaker Installer.iss`
   to your repo, e.g. `https://github.com/YourName/Aa-Tweaker/releases/latest/download/FontChanger.exe`.
3. Build the installer with Inno Setup 6:

```bat
ISCC.exe "installer\Aa Tweaker Installer.iss"
```

Output: `dist\Aa Tweaker Installer.exe` (small; fetches the app during install).

Regenerate the installer artwork from `assets\Aa-Tweaker.png` with:

```bat
cd installer && python make_images.py
```

Note: the project icon/logo images shipped here are assets provided by the
author; if you redistribute widely, make sure the artwork is yours or is
licensed for that use.

## License

MIT — see [LICENSE](LICENSE).