<div align="center">

<img src="assets/gdm-logo.png" width="80" alt="Neon Haze">

# NEON HAZE 2049

**A futuristic GNOME customization** · Fedora / Ubuntu / Debian / Arch · Noir / cyberpunk

![Neon Haze Noir desktop on Fedora GNOME with a transparent panel, Ptyxis and Fastfetch](assets/desktop-preview.png)

*Neon Haze Noir running on @joaostack's Fedora desktop.*

Original desktop concept by **Jarvis (OpenAI)** for **@joaostack**.

</div>

## Neon dashboard

From the repository root, install the terminal UI dependencies once and start Neon.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-tui.txt
./neon
```

Start with **Install** for a new desktop. For an existing setup, choose a theme
and select **Configure theme**. Review the proposed changes before confirming.
The dashboard stays open after each operation. When system packages or GDM
require privileges, Neon temporarily returns control to the terminal.
Use `./neon tui --dry-run` to explore without applying changes.

| Key | Action |
| --- | --- |
| / | Search by theme name, command key or folder color |
| ↑ / ↓ | Browse palettes and local wallpaper previews |
| Enter | Focus the configuration button, then press again to open it |
| F2 | Install everything, icons, developer tools or browsers |
| F3 | Customize individual components, the top bar or Firefox |
| F4 | Create, inspect, restore or delete backups |
| F5 | Check dependencies, update or uninstall |
| F6 | Choose a wallpaper or open its full preview |
| Tab / Space | Move between controls or toggle a selection |
| Esc | Return to the previous screen |
| q | Quit from the theme list |

### Top bars

Press **F3**, choose **Top bar only**, then pick a style. This leaves the dock
and Astra Monitor settings intact. All 24 themes support the original floating
capsules plus eighteen alternatives. The GNOME User Themes extension must be enabled.

| Style | Appearance |
| --- | --- |
| Solid | Continuous dark background |
| Glass | Translucent strip with a fine border |
| Wire | Outlined controls |
| Tiles | Square buttons |
| Islands | Three rounded groups |
| Rail | Accent line along the bottom |
| Signal | Highlighted clock |
| Minimal | Text and icons on a transparent bar |
| Terminal | Square blocks with accent edges |
| Halo | Soft glow around the buttons |
| Contour | Fine floating outlines and highlighted clock |
| Aurora | Subtle vertical gradient and warm lower edge |
| Obsidian | Matte rounded groups, minimal controls |
| Ribbon | Dark strip with a luminous lower edge |
| Telemetry | Compact instrument-panel blocks |
| Stealth | Low-profile, subdued tinted controls |
| Orbit | Rounded status groups and high-contrast clock |
| Metro | Crisp rectangular tabs with accent edges |

## Command-line automation

Explicit commands also work with standard Python. For the short command
on your PATH, run `mkdir -p ~/.local/bin` and
`ln -s "$PWD/neon" ~/.local/bin/neon` once from the repository root.
Use `./neon install --help` for full and partial installation options.

```bash
./neon themes
./neon doctor
./neon preview oxford
./neon install oxford --dry-run
./neon install oxford
./neon apply harbor
./neon customize slate --only panel dev
./neon apply slate --only top-bar --top-bar islands
./neon apply slate --only firefox
./neon wallpaper matrix --wallpaper signal
./neon backup
./neon backup --list
./neon restore BACKUP_ID --dry-run
./neon restore BACKUP_ID
./neon backup --clean --dry-run
./neon update --dry-run
./neon uninstall --dry-run
```

Use `install` for initial setup. The `apply` command reuses installed packages,
fonts and extensions, leaves GDM alone and loads local theme assets. It may
install the bundled VS Code theme if missing. Choose components with
`--only desktop panel gtk dev code browsers` or use `customize` interactively.
For example, `./neon apply trace --only dev` only updates Starship, Fastfetch
and Neovim, without installing shell tools. Run `doctor` to check dependencies
and wallpaper files. It returns a nonzero exit status for missing prerequisites.
Use `update` on a clean main branch to pull from origin with fast-forward only.

Full installs and switches that include `desktop` add missing minimize and
maximize buttons on the same side as close. Existing buttons stay in place.
Uninstall restores the previous layout if you kept the one Neon applied.

With Rewaita 1.1.9 and its newer preset layout, Neon saves the dark preset
under `data/themes/dark` and renders the GTK 3 and 4 palettes directly.
This avoids the old theme lookup in the 1.1.9 CLI. To retry a failed Violet
Orbit switch, run `./neon apply violet --only desktop gtk` and restart affected apps.

The CLI uses standard Python by default. With ImageMagick available, `preview`
draws the wallpaper in a color terminal. Add `--open` to open the full photo.

### Restore scope

Replace `BACKUP_ID` with an exact timestamp from `backup --list`.
Restore previews all changes and requires typing `RESTORE`. It takes a fresh
safety snapshot before writing. It restores managed GNOME and extension keys,
Ptyxis settings and existing saved files for GTK, Rewaita, developer tools,
VS Code (native and Flatpak) and browsers. External XDG paths are stored under
`files-xdg/config`, `files-xdg/data` or `files-xdg/state`; existing home-relative
backups keep their original layout. Redirected paths are rejected rather than
followed. Listed files are replaced in full, including any later
personal edits. Review the list first. Files absent from the snapshot are kept.
Automatic install backups can be partial. System GDM files, packages, shell
startup files and extension binaries are outside the restore scope.

When a GSettings key is locked or a write fails, Neon lists the affected keys
and continues with independent changes. A partial theme operation exits with
code `3` and the dashboard shows **Partially applied**. For example, if
`gsettings writable org.gnome.desktop.interface icon-theme` returns `false`,
GNOME keeps its current icons. Neon leaves system policies unchanged.

## Choose a theme

Run `./neon`, highlight a theme, and press **F2** for installation options.
Neon Haze Noir is the default. Short terminals hide the wallpaper thumbnail.

| Key | Theme | Papirus-Dark folders | CLI |
| --- | --- | --- | --- |
| 1 | Neon Haze Noir | Orange | `classic` |
| 2 | Matrix Black | Green | `matrix` |
| 3 | Arctic Pulse | Blue | `arctic` |
| 4 | Sakura Dusk | Pink | `sakura` |
| 5 | Violet Orbit | Violet | `violet` |
| 6 | Ember Core | Red | `ember` |
| 7 | Abyss Tide | Teal | `abyss` |
| 8 | Dune Afterglow | Orange | `dune` |
| 9 | Mist Grove | Green | `mist` |
| 10 | Pacific Crest | Teal | `pacific` |
| 11 | Lunar Lake | Violet | `lunar` |
| 12 | Tokyo Bloom | Pink | `tokyo` |
| 13 | Cipher Green | Green | `cipher` |
| 14 | Trace Copper | Orange | `trace` |
| 15 | Red Team | Red | `red` |
| 16 | Slate Office | Blue | `slate` |
| 17 | Cobalt Tower | Blue | `cobalt` |
| 18 | Alpine Quiet | Teal | `alpine` |
| 19 | Walnut Studio | Orange | `walnut` |
| 20 | Harbor Blue | Blue | `harbor` |
| 21 | Oxford Ink | Red | `oxford` |
| 22 | Shoji Moss | Green | `shoji` |
| 23 | Span Silver | Violet | `span` |
| 24 | Stack Protocol | Teal | `stack` |

**Stack Protocol** is a personal cyber-noir preset for João, with graphite-blue
surfaces, electric cyan and amber accents, and an original 4K vector HUD
wallpaper. Try it with the Orbit or Telemetry top bar:

```bash
./neon apply stack --top-bar telemetry --dry-run
./neon apply stack --top-bar orbit
```

All 24 use a 48 px dock, a matching cursor and Papirus-Dark application icons.
By default they share a fully transparent top bar with rounded, tinted indicator
capsules, a blurred dock using Dash to Dock's built-in theme, and 90% Ptyxis
background opacity. Application blur is limited to Ptyxis, not all windows.
If GNOME User Themes is unavailable, the installer retains the tinted blurred
panel as a fallback.
The installer reuses Papirus-Dark or installs `papirus-icon-theme`
via sudo and your distribution's package manager, including in `--icons-only` mode. Local themes named
`Papirus-Dark-NeonHaze-<Color>` inherit from Papirus-Dark and override folder
icons without editing the shared package. Cleanup keeps the package and
archives only marked Neon Haze variants and legacy managed Hatter copies.

To update just the classic icon set, run `./neon install classic --icons-only`.

| Arctic Pulse | Sakura Dusk | Violet Orbit |
| --- | --- | --- |
| ![Snowy peaks](themes/arctic/assets/wallpaper.jpg) | ![Cherry blossoms](themes/sakura/assets/wallpaper.jpg) | ![Stars over pines](themes/violet/assets/wallpaper.jpg) |

| Ember Core | Abyss Tide |
| --- | --- |
| ![Lava](themes/ember/assets/wallpaper.jpg) | ![Jellyfish](themes/abyss/assets/wallpaper.jpg) |


| Dune Afterglow | Mist Grove | Pacific Crest |
| --- | --- | --- |
| ![Dunes](themes/dune/assets/wallpaper.jpg) | ![Pines](themes/mist/assets/wallpaper.jpg) | ![Surf](themes/pacific/assets/wallpaper.jpg) |

| Lunar Lake | Tokyo Bloom |
| --- | --- |
| ![Milky Way](themes/lunar/assets/wallpaper.jpg) | ![Tokyo](themes/tokyo/assets/wallpaper.jpg) |

### Security and systems

| Cipher Green | Trace Copper | Red Team |
| --- | --- | --- |
| ![Green terminal](themes/cipher/assets/wallpaper.jpg) | ![Copper circuit board](themes/trace/assets/wallpaper.jpg) | ![Red light in darkness](themes/red/assets/wallpaper.jpg) |
| Phosphor green and mint | Copper and navy | Coral red on near-black |

### Professional

| Slate Office | Cobalt Tower | Alpine Quiet |
| --- | --- | --- |
| ![Graphite facade](themes/slate/assets/wallpaper.jpg) | ![City at dusk](themes/cobalt/assets/wallpaper.jpg) | ![Monochrome peaks](themes/alpine/assets/wallpaper.jpg) |
| Cool gray on graphite | Steel blue and navy | Sage and warm ivory |

| Walnut Studio | Harbor Blue | Oxford Ink |
| --- | --- | --- |
| ![Wooden staircase](themes/walnut/assets/wallpaper.jpg) | ![Ocean swells](themes/harbor/assets/wallpaper.jpg) | ![Book spines](themes/oxford/assets/wallpaper.jpg) |
| Warm walnut and parchment | Midnight blue and sea mist | Burgundy and antique gold |

| Shoji Moss | Span Silver |
| --- | --- |
| ![Japanese interior](themes/shoji/assets/wallpaper.jpg) | ![Bridge in fog](themes/span/assets/wallpaper.jpg) |
| Moss and rice paper | Silver and soft violet |

Outside an interactive terminal, pass the theme name explicitly. To switch back, rerun
the installer with the other choice. Reload the unpacked Chromium theme if needed.

```bash
./neon install classic
./neon install matrix --dry-run
./neon install matrix
# Update only icons and cursor on an existing desktop
./neon install matrix --icons-only
# Set up the shell and apply developer themes without changing GNOME
./neon install arctic --dev-only
```

Cursor compatibility: full installs, icon-only installs and desktop switches
set GNOME's cursor selection, the native Xcursor default alias and persistent
Flatpak cursor environment variables. Flatpak uses the existing read-only
host icon mounts; no extra filesystem permissions are granted. Restart apps
such as Sober to pick up changes. Uninstall restores the previous managed
cursor keys without removing unrelated Flatpak overrides.

All 24 themes generate matching Starship, Neovim and Fastfetch colors.
Full installs and `--dev-only` install missing Git, Zsh, Starship, eza, Oh My Zsh,
zsh-autosuggestions and zsh-syntax-highlighting. Neovim and Fastfetch are themed
without installing their executables. Start Zsh with `exec zsh`. The login shell
is unchanged. Cleanup removes the marked .zshrc block and keeps installed software.

The shell setup supports apt, dnf, pacman, zypper, apk and xbps-install.
On other Linux distributions, provide Git and Zsh first. If Starship or eza
is unavailable, the installer checks the official GitHub release's SHA-256
before installing in `~/.local/bin`. This requires a compatible Linux build.
The full GNOME setup still targets Fedora, Ubuntu, Debian and Arch families.
Open a new terminal, run `fastfetch` or restart Neovim to see the changes.
Neovim uses `colors/neon-haze.lua` and a startup hook under `after/plugin`.
Your init.lua stays intact. Set `vim.g.neon_haze_transparent` to true or false
to override automatic transparency.

The installer uses `STARSHIP_CONFIG` or the default `starship.toml`, and
`fastfetch/config.jsonc` under the XDG config directory. It recolors existing
Neon Haze layouts and installs a default layout for other configurations.
With backups enabled, the first originals are saved under `$XDG_STATE_HOME/neon-haze-2049/developer`
(default `~/.local/state/neon-haze-2049/developer`). Uninstall restores them.
Locally edited files are left untouched on subsequent runs and uninstall.

**Matrix Black** uses a matte graphite desktop, dark green fern leaves, a
48 px dock, a transparent panel with dark indicator capsules, green Astra Monitor indicators, Papirus-Dark icons with green folders,
a phosphor-green Matrix Black cursor with a graphite outline,
and matching GTK, Ptyxis, VS Code and browser palettes. The optional GDM setup
uses the Matrix wallpaper and green accent with the shared logo.

![Matrix Black wallpaper](themes/matrix/assets/wallpaper.jpg)

## Wallpaper gallery

All 28 Unsplash photos are included locally at 3840 × 2160. The desktop screenshot shows the older release.
Press **F6** to choose a wallpaper for the highlighted theme.
The **Original** option now selects a neon street scene. Matrix has three
wallpapers; the other themes keep their dedicated artwork. An explicit
theme name uses that theme's default unless you specify `--wallpaper`. The optional
GDM install uses the same image.

| Neon Haze Noir | Matrix Black |
| --- | --- |
| 1 · Cyberpunk ![Cyberpunk wallpaper](assets/cyberpunk.jpg) | 1 · Matrix ![Matrix Black](themes/matrix/assets/wallpaper.jpg) |
| 2 · Monsoon ![Rain over the city](assets/wallpapers/monsoon.jpg) | 2 · Relay ![Green light](themes/matrix/assets/wallpapers/relay.jpg) |
| 3 · Eclipse ![Amber skyline](assets/wallpapers/eclipse.jpg) | 3 · Signal ![Aurora](themes/matrix/assets/wallpapers/signal.jpg) |
| 4 · Original ![Neon street](assets/wallpaper.jpg) | |

To change just the desktop wallpaper, run `./neon wallpaper`
or select it directly:

```bash
./neon wallpaper classic # Cyberpunk default
./neon wallpaper classic --wallpaper original
./neon wallpaper classic --wallpaper monsoon
./neon wallpaper matrix --wallpaper signal
```

## What's included in the classic theme

| Component | Configuration |
|---|---|
| GNOME | Space Grotesk Medium 11 pt for the interface and document text, orange accent, dark UI, Papirus-Dark with orange folders, amber Adwaita-derived cursor |
| Shell | Dash to Dock (48 px), transparent top bar with rounded indicator capsules, integrated dock theme with blur, Astra Monitor (Space Grotesk 11 pt, CPU/GPU/RAM in amber/cyan/pink) |
| Extensions | Inventory of 14 enabled extensions and their portable dconf settings |
| GTK 2 / 3 / 4, libadwaita | Palette for GTK2, legacy GTK3/4 colors and Rewaita for modern GTK; toolkit-native widget geometry |
| Flatpak | Scoped GTK3/4 palettes in each installed app's config directory (including Sober); no additional sandbox permissions; Qt Adwaita-Dark for FMIT if installed |
| Ptyxis | Neon Haze Noir palette, JetBrainsMono Nerd Font (non-Mono variant), background opacity 90%, Ptyxis-only window blur, block cursor |
| VS Code | Declarative VSIX: Neon Haze Noir + JetBrains Nerd Font |
| Firefox | Local userChrome palette, preserves existing imports and user.js |
| Chrome / Chromium | Permission-free declarative Manifest V3 theme |
| GDM (optional) | Greeter logo, dark/orange interface, background preference via standard dconf profile |

## Install

The installer reads `ID` and `ID_LIKE` from the system's os-release file.
Derivatives need the same package names and repositories as their parent.
Use a regular GNOME Shell session (42 or newer), Git, sudo, and updated
Python 3.10+ with tarfile data filters. The full installer expects a writable
system package database. Immutable desktops and other desktop environments
are outside its scope.

| Family | Manager | Desktop integration |
| --- | --- | --- |
| Fedora Workstation | DNF | adw-gtk3, Ptyxis and Places Menu |
| Ubuntu / Debian | APT | dconf-cli, GNOME Shell extensions, Ptyxis when available |
| Arch Linux | pacman | adw-gtk-theme, Ptyxis and GNOME Shell extensions |

Keep package indexes current before installing. On Ubuntu, enable Universe
for Flatpak and Papirus. On Arch, use a fully updated system. The script
runs `pacman -S --needed` without syncing package databases or upgrading the OS.
Use `--dry-run` to see the detected manager without installing anything.

On Ubuntu sessions, the installer reuses Ubuntu's dock, indicators and tiling
extension when present. It also looks for Firefox Snap profiles. Unavailable
extension downloads produce warnings and installation continues. On desktops
without a native accent setting, Rewaita uses the preset color for GTK.
The GTK 3 fallback is Adwaita-dark. GTK2 uses a native gtkrc color palette;
GTK4 before 4.16 uses named colors instead of CSS custom properties.
The accented Rewaita window border is rendered for GTK3/4 without changing
corner radii or adding borders to maximized, fullscreen or tiled windows.
Flatpaks have separate XDG config directories, so Neon writes a managed palette
and import for each installed application (including Rewaita itself) rather
than relying on host CSS permissions alone. Sandbox palettes are updated even
if GNOME's host color settings are locked. Existing app CSS is preserved and
remains able to override the palette. After installing a new Flatpak, or
changing themes, run
`./neon apply classic --only gtk` (replace `classic` with the selected theme).
Restart affected apps; this styles native GTK dialogs and controls, not
game-rendered or other non-GTK interfaces. If Ptyxis is absent, the palette is saved
without changing the default terminal.

Run from a logged-in GNOME session, as your normal user (not root):

```bash
git clone https://github.com/joaostack/gnome-neon-haze-2049.git
cd gnome-neon-haze-2049
./neon install classic --dry-run
./neon install classic
```

Missing packages are installed with sudo using the detected manager.
GNOME extensions and Rewaita are fetched from their official services; existing
extensions are reused, not forcibly upgraded. VS Code is configured if installed.
Some extensions and GTK applications require logout/login or restart.

Extra options:

```bash
./neon install classic --skip-browsers
./neon install classic --browsers-only
./neon install classic --gdm
```

The last option adds the standard greeter dconf configuration and two public assets
in /usr/local/share. It does not replace GNOME Shell resources, disable
authentication, or restart GDM. GDM's rendering depends on the greeter version;
the logo/background are settings, not a guarantee of full shell theming.
See [GNOME admin guide](https://help.gnome.org/system-admin-guide/login-logo.html).
Omit --gdm if you do not want any system-wide greeter changes.

For Firefox, press **F3** and choose **Firefox only** to refresh the palette
without changing Chromium. Fully quit Firefox and reopen it. Neon loads its
stylesheet after Rewaita and preserves other imports. If no profile was
updated, check the active directory in `about:profiles` and the
`toolkit.legacyUserProfileCustomizations.stylesheets` preference in `user.js`.

The installer only changes CSS and the
legacy userChrome enable preference in relative local profiles. Existing
explicit false settings are respected. For Chrome/Chromium, visit
`chrome://extensions`, enable Developer mode, click **Load unpacked**, and select
`~/.local/share/neon-haze-2049/chromium`. Chrome is not auto-installed.
No unsigned extension is forced into a browser or installed by modifying
browser policy; see [Chrome theme documentation](https://developer.chrome.com/docs/extensions/develop/ui/themes).

## Layout

```text
assets/
  browsers/     Firefox CSS + Chromium manifest
  fonts/        Space Grotesk and JetBrains Nerd Font, with licenses
  ptyxis/       terminal palette
  rewaita/      original preset and preferences
  vscode/       declarative theme source + VSIX manifest
  icons.tar.gz  licensed icon and cursor snapshots (no icon cache)
  cyberpunk.jpg   default Noir wallpaper
  desktop-preview.png  actual Fedora desktop
  wallpaper.jpg   alternate Noir wallpaper
  gdm-logo.png
config/
  appearance.json
  extensions.json
  extensions/  portable extension preferences (dconf keyfiles)
  gdm/         opt-in greeter configuration
neon            CLI launcher
scripts/
  cli.py        command routing and diagnostics
  picker.py     dashboard launcher
  tui.py        Textual dashboard and configuration forms
  operations.py review, confirmation and execution
  panels.py     top bar styles
  catalog.py    presets and wallpaper paths
  render.py     editor and terminal configuration
  quick.py      local theme switching
  snapshots.py  scoped backup and restore
  install.py    internal installation and cleanup functions
  shell_setup.py
tests/
  test_install.py
```

## Uninstall and return to GNOME defaults

Choose **System → Uninstall Neon** or run

```bash
./neon uninstall --dry-run
./neon uninstall
```

Type **UNINSTALL** in the terminal to proceed. Enter or Ctrl+C cancels at the
confirmation. Close themed apps first, then sign out and back in afterwards.
This removes all 24 theme variants from the active desktop. GNOME uses your
distribution's defaults for interface, fonts, icons, cursor and wallpaper.

- The cleanup resets selected dconf keys, including bundled extension preferences
  and the Shell user theme. It preserves other enabled extensions. It disables
  bundled extensions and archives user copies recorded as newly installed by
  this installer. Older installations have no ownership record, so their
  extension files stay installed and disabled.
- Theme files move to the timestamped backup under `removed/`. Edited files
  and dconf snapshots use `files/` and `dconf/`. Backups are retained.
- The cleanup removes matching GTK, Flatpak, Ptyxis, Firefox and VS Code
  customizations. It keeps personal CSS, browser data, user.js, shared packages,
  Flatpak apps and the Rewaita application. If you loaded the unpacked theme
  in Chromium, reset it in Settings → Appearance.
- If the bundled GDM configuration is present, sudo moves it and its project
  assets to `/var/backups/neon-haze-2049/` and updates dconf. A modified GDM
  configuration is left untouched.

## Backups, scope and tests

Backups are enabled by default. Use these options separately.

```bash
./neon install dune --no-backup
./neon backup --clean --dry-run
./neon backup --clean
```

`--no-backup` skips new user snapshots, original developer files and GDM
keyfile copies for this install. Replaced settings may be lost. Existing
backups stay intact. The installer still records which files it manages.

**Backups → Delete all backups** or `./neon backup --clean` lists timestamped user backups. Type
`DELETE` in a terminal to delete the listed directories. This excludes
symlinks, unrelated directories, active developer state and system GDM backups.
Neither cleanup nor uninstall accepts `--no-backup`.

A normal install creates a timestamped backup under
`~/.local/state/neon-haze-2049/backups/` for changed user files and dconf
settings. Extension configuration is merged; unrelated enabled extensions are
preserved. Vitals is disabled only when Astra Monitor is available. Machine-specific monitor
connectors, mounted storage, browser identities, recent applications and
credentials are intentionally not exported.

To recover, copy the relevant files back from the backup; apply the saved dconf
keyfiles to their corresponding dconf paths with `dconf load /path/ < file.ini`.
Backups contain your local settings: never upload them to a public repository.
For optional GDM changes, the previous keyfile, logo and wallpaper assets (when present)
are kept under `/var/backups/neon-haze-2049/<timestamp>/`. Restore the previous keyfile
and matching assets together, then run `sudo dconf update`.

```bash
python3 -m unittest discover -s tests -v
python3 -m py_compile neon
./neon install classic --dry-run --gdm
```

Tests check manifests, assets, archive extraction, corner preferences, portable
extension configuration, JSONC preservation, and dry-run behavior. A full
fresh-install visual check on each desktop remains pending.

## Credits & licensing

- Original configuration, visuals, palette, theme and script: João / Jarvis (OpenAI). See LICENSE.
- Desktop preview supplied by @joaostack. The previous artwork visible in that screenshot is excluded from the MIT license.
- The bundled photographs use the [Unsplash License](https://unsplash.com/license). See [photo metadata](assets/unsplash.json) for the local paths and source IDs.
- Stack Protocol's original vector wallpaper was created for this project; see [original artwork metadata](assets/original-wallpapers.json) and [editable SVG](themes/stack/assets/wallpaper.svg). It uses the MIT license.
- [Papirus](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme) at e37bfc3183379430e26bf46769c7e8cd715a8c10. Each bundle includes unmodified folder SVGs under standard icon names, AUTHORS and LICENSE (GPLv3).
- All seven cursors: recolored Adwaita cursor artwork by the [GNOME Project](https://www.gnome.org/), CC BY-SA 3.0; original shapes, modified colors, original notices included in archive. Modifications distributed under the same CC BY-SA license.
- [Space Grotesk](https://github.com/floriankarsten/space-grotesk) and [JetBrains Nerd Font](https://github.com/ryanoasis/nerd-fonts) v3.5.1: OFL notices included beside fonts; non-Mono variant intentional.
- [Rewaita](https://github.com/swordpuffin/rewaita) handles GTK theming. Extensions are installed directly from [GNOME Extensions](https://extensions.gnome.org/), under their respective upstream licenses, not republished here.

Third-party assets retain their original licenses; the MIT license applies
only to original code and configuration, not third-party artwork/fonts.

## Unsplash photographers

| Wallpaper | Photo credit |
| --- | --- |
| `classic` | [Pema G. Lama](https://unsplash.com/photos/people-walking-on-street-during-night-time-Lfh0wUAJXpA) |
| `monsoon` | [Nicolas Caetano](https://unsplash.com/photos/a-woman-walking-down-a-street-holding-an-umbrella-zgfysCfy0zg) |
| `eclipse` | [Mykyta Kravčenko](https://unsplash.com/photos/city-skyline-silhouette-at-sunset-over-water-6oImh1AIAnU) |
| `original` | [kevin laminto](https://unsplash.com/photos/people-walking-on-walkway-during-nighttime-7PqRZK6rbaE) |
| `matrix` | [Kendal](https://unsplash.com/photos/green-ferns-on-a-black-background-hnysCJrPpkc) |
| `relay` | [Pawel Czerwinski](https://unsplash.com/photos/a-blurry-photo-of-a-black-and-green-background-RmMCdS-Nh74) |
| `signal` | [v2osk](https://unsplash.com/photos/green-aurora-borealis-over-glacial-lagoon-WNS__aBJjl4) |
| `arctic` | [Ryan Zi](https://unsplash.com/photos/calm-body-of-water-SWTJFJfF-dQ) |
| `sakura` | [Fabio Montello](https://unsplash.com/photos/pagoda-with-mount-fuji-and-cherry-blossoms-Y0A9rXbn4x0) |
| `violet` | [Joshua Woroniecki](https://unsplash.com/photos/green-trees-under-starry-night-3mXIZP6_6zY) |
| `ember` | [Ása Steinarsdóttir](https://unsplash.com/photos/black-and-brown-rock-formation-_xmAPHUXXiU) |
| `abyss` | [James Jeremy Beckers](https://unsplash.com/photos/a-bunch-of-jellyfish-floating-in-the-water-ZaTMO1BFvkc) |
| `dune` | [Mikk Tõnissoo](https://unsplash.com/photos/black-textile-PWf-Dr2qpOo) |
| `mist` | [Kyle Glenn](https://unsplash.com/photos/green-leafed-pine-trees-SrASYZZpyjw) |
| `pacific` | [Polina Kuzovkova](https://unsplash.com/photos/ocean-waves-crashing-on-shore-during-daytime-0-FBo3a8ytU) |
| `lunar` | [Pascal Debrunner](https://unsplash.com/photos/milky-way-and-mountains-reflected-in-a-serene-lake-HUYPJupBvwE) |
| `tokyo` | [Jezael Melgoza](https://unsplash.com/photos/people-walking-between-city-building-_noSmX8Kgoo) |
| `cipher` | [Jake Walker](https://unsplash.com/photos/green-computer-code-on-screen-MPKQiDpMyqU) |
| `trace` | [Vishnu Mohanan](https://unsplash.com/photos/close-up-of-dark-blue-circuit-board-pfR18JNEMv8) |
| `red` | [Shivam Baraik](https://unsplash.com/photos/red-and-black-light-on-dark-room-LlabnED2iHY) |
| `slate` | [Samuel Scalzo](https://unsplash.com/photos/a-black-and-white-photo-of-a-building-xyuYk9oLA8I) |
| `cobalt` | [cody gallo](https://unsplash.com/photos/city-skyline-across-body-of-water-during-night-time-naT-IzeqwuY) |
| `alpine` | [Mathias Reding](https://unsplash.com/photos/a-black-and-white-photo-of-a-mountain-range--6uN87kZrdE) |
| `walnut` | [Declan Sun](https://unsplash.com/photos/modern-wooden-staircase-with-warm-ambient-lighting-J9NFc4iJmrA) |
| `harbor` | [Michael Benz](https://unsplash.com/photos/high-angle-photo-of-sea-with-waves-IgWNxx7paz4) |
| `oxford` | [Rui Silva sj](https://unsplash.com/photos/black-and-white-book-page-scUdSwpa95Q) |
| `shoji` | [Diego Guzmán](https://unsplash.com/photos/empty-dim-room-y6tOD26Z1_E) |
| `span` | [Tom van Hoogstraten](https://unsplash.com/photos/conjunction-bridge-under-white-sky-1JWmFju8vVg) |
