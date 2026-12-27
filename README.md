<div align="center">

<img src="assets/gdm-logo.png" width="80" alt="Neon Haze">

# NEON HAZE 2049

**A futuristic GNOME customization** · Fedora / Ubuntu / Debian / Arch · Noir / cyberpunk

![Neon Haze Noir desktop on Fedora GNOME with a transparent panel, Ptyxis and Fastfetch](assets/desktop-preview.png)

*Neon Haze Noir running on @joaostack's Fedora desktop.*

Original desktop concept by **Jarvis (OpenAI)** for **@joaostack**.

</div>

## Choose a theme

Run `bash install.sh` in a terminal. Press **Enter** or **1** for the original
Neon Haze Noir. Choose **2–7** for the other themes, **0** for cleanup or
**q** to quit. The installer shows color swatches in compatible terminals.
Use `NO_COLOR=1 bash install.sh` to disable colors.

| Key | Theme | Papirus-Dark folders | CLI |
| --- | --- | --- | --- |
| 1 | Neon Haze Noir | Orange | `classic` |
| 2 | Matrix Black | Green | `matrix` |
| 3 | Arctic Pulse | Blue | `arctic` |
| 4 | Sakura Dusk | Pink | `sakura` |
| 5 | Violet Orbit | Violet | `violet` |
| 6 | Ember Core | Red | `ember` |
| 7 | Abyss Tide | Teal | `abyss` |

All seven use a 48 px dock, a matching cursor and Papirus-Dark application icons.
They also share a fully transparent top bar with rounded, tinted indicator
capsules, a blurred dock using Dash to Dock's built-in theme, and 90% Ptyxis
background opacity. Application blur is limited to Ptyxis, not all windows.
If GNOME User Themes is unavailable, the installer retains the tinted blurred
panel as a fallback.
The installer reuses Papirus-Dark or installs `papirus-icon-theme`
via sudo and your distribution's package manager, including in `--icons-only` mode. Local themes named
`Papirus-Dark-NeonHaze-<Color>` inherit from Papirus-Dark and override folder
icons without editing the shared package. Cleanup keeps the package and
archives only marked Neon Haze variants and legacy managed Hatter copies.

To update just the classic icon set, run `bash install.sh --theme classic --icons-only`.

| Arctic Pulse | Sakura Dusk | Violet Orbit |
| --- | --- | --- |
| ![Aurora](themes/arctic/assets/wallpaper.png) | ![Cherry blossoms](themes/sakura/assets/wallpaper.png) | ![Orbit](themes/violet/assets/wallpaper.png) |

| Ember Core | Abyss Tide |
| --- | --- |
| ![Lava](themes/ember/assets/wallpaper.png) | ![Jellyfish](themes/abyss/assets/wallpaper.png) |


Without a terminal the installer defaults to classic. To switch back, rerun
the installer with the other choice. Reload the unpacked Chromium theme if needed.

```bash
bash install.sh --theme classic
bash install.sh --theme matrix --dry-run
bash install.sh --theme matrix
# Update only icons and cursor on an existing desktop
bash install.sh --theme matrix --icons-only
# Set up the shell and apply developer themes without changing GNOME
bash install.sh --theme arctic --dev-only
```

All seven themes generate matching Starship, Neovim and Fastfetch colors.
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
The first originals are saved under `$XDG_STATE_HOME/neon-haze-2049/developer`
(default `~/.local/state/neon-haze-2049/developer`). Uninstall restores them.
Locally edited files are left untouched on subsequent runs and uninstall.

**Matrix Black** uses a matte graphite desktop, green digital rain, a
48 px dock, a transparent panel with dark indicator capsules, green Astra Monitor indicators, Papirus-Dark icons with green folders,
a phosphor-green Matrix Black cursor with a graphite outline,
and matching GTK, Ptyxis, VS Code and browser palettes. The optional GDM setup
uses the Matrix wallpaper and green accent with the shared logo.

![Matrix Black wallpaper](themes/matrix/assets/wallpaper.png)

## Wallpaper gallery

Neon Haze Noir defaults to the Cyberpunk wallpaper shown in the desktop preview.
Press **Enter** for the default, or select another wallpaper from the gallery.
The original Noir artwork remains available as **Original**. Matrix has three
wallpapers; the other themes keep their dedicated artwork. An explicit
`--theme` uses that theme's default unless you specify `--wallpaper`. The optional
GDM install uses the same image.

| Neon Haze Noir | Matrix Black |
| --- | --- |
| 1 · Cyberpunk ![Cyberpunk wallpaper](assets/cyberpunk.jpg) | 1 · Matrix ![Matrix Black](themes/matrix/assets/wallpaper.png) |
| 2 · Monsoon ![Rain over the city](assets/wallpapers/monsoon.png) | 2 · Relay ![Green portal](themes/matrix/assets/wallpapers/relay.png) |
| 3 · Eclipse ![Amber skyline](assets/wallpapers/eclipse.png) | 3 · Signal ![Green wireframe ridges](themes/matrix/assets/wallpapers/signal.png) |
| 4 · Original ![Original Noir artwork](assets/wallpaper.png) | |

To change just the desktop wallpaper, run `bash install.sh --wallpaper-only`
or select it directly:

```bash
bash install.sh --theme classic --wallpaper-only # Cyberpunk default
bash install.sh --theme classic --wallpaper original --wallpaper-only
bash install.sh --theme classic --wallpaper monsoon --wallpaper-only
bash install.sh --theme matrix --wallpaper signal --wallpaper-only
```

## What's included in the classic theme

| Component | Configuration |
|---|---|
| GNOME | Space Grotesk Medium, orange accent, dark UI, Papirus-Dark with orange folders, amber Adwaita-derived cursor |
| Shell | Dash to Dock (48 px), transparent top bar with rounded indicator capsules, integrated dock theme with blur, Astra Monitor (CPU/GPU/RAM in amber/cyan/pink) |
| Extensions | Inventory of 14 enabled extensions and their portable dconf settings |
| GTK 3 / 4, libadwaita | Rewaita dark preset, rounded corners, amber accents |
| Flatpak | Read-only access to six theme CSS files; Rewaita alone can write them; Qt Adwaita-Dark for FMIT if installed |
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
The GTK 3 fallback is Adwaita-dark. If Ptyxis is absent, the palette is saved
without changing the default terminal.

Run from a logged-in GNOME session, as your normal user (not root):

```bash
git clone https://github.com/joaostack/gnome-neon-haze-2049.git
cd gnome-neon-haze-2049
bash install.sh --dry-run
bash install.sh
```

Missing packages are installed with sudo using the detected manager.
GNOME extensions and Rewaita are fetched from their official services; existing
extensions are reused, not forcibly upgraded. VS Code is configured if installed.
Some extensions and GTK applications require logout/login or restart.

Extra options:

```bash
bash install.sh --skip-browsers
bash install.sh --browsers-only
bash install.sh --gdm
```

The last option adds the standard greeter dconf configuration and two public assets
in /usr/local/share. It does not replace GNOME Shell resources, disable
authentication, or restart GDM. GDM's rendering depends on the greeter version;
the logo/background are settings, not a guarantee of full shell theming.
See [GNOME admin guide](https://help.gnome.org/system-admin-guide/login-logo.html).
Omit --gdm if you do not want any system-wide greeter changes.

Firefox: restart after installation. The installer only changes CSS and the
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
  wallpaper.png   original Noir wallpaper
  gdm-logo.png
config/
  appearance.json
  extensions.json
  extensions/  portable extension preferences (dconf keyfiles)
  gdm/         opt-in greeter configuration
scripts/
  install.py
tests/
  test_install.py
install.sh
```

## Uninstall and return to GNOME defaults

Select **0** in the main menu or run:

```bash
bash install.sh --uninstall --dry-run
bash install.sh --uninstall
```

Type **LIMPAR** in the terminal to proceed. Enter or Ctrl+C cancels at the
confirmation. Close themed apps first, then sign out and back in afterwards.
This removes all seven theme variants from the active desktop. GNOME uses your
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

Every install creates a timestamped backup under
`~/.local/state/neon-haze-2049/backups/` for changed user files and dconf
settings. Extension configuration is merged; unrelated enabled extensions are
preserved. Vitals is disabled in favor of Astra. Machine-specific monitor
connectors, mounted storage, browser identities, recent applications and
credentials are intentionally not exported.

To recover, copy the relevant files back from the backup; apply the saved dconf
keyfiles to their corresponding dconf paths with `dconf load /path/ < file.ini`.
Backups contain your local settings: never upload them to a public repository.
For optional GDM changes, the previous keyfile is kept under `/var/backups/neon-haze-2049/<timestamp>/`
(if present); remove only the new 90-neon-haze keyfile or restore its backup and
run sudo dconf update.

```bash
python3 -m unittest discover -s tests -v
bash -n install.sh
bash install.sh --dry-run --gdm
```

Tests check manifests, assets, archive extraction, corner preferences, portable
extension configuration, JSONC preservation, and dry-run behavior. A full
fresh-install visual check on each desktop remains pending.

## Credits & licensing

- Original configuration, visuals, palette, theme and script: João / Jarvis (OpenAI). See LICENSE.
- Desktop preview supplied by @joaostack. Cyberpunk 2077 wallpaper supplied by @joaostack; artwork belongs to its respective rights holders and is not covered by this repository's MIT license.
- [Papirus](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme) at e37bfc3183379430e26bf46769c7e8cd715a8c10. Each bundle includes unmodified folder SVGs under standard icon names, AUTHORS and LICENSE (GPLv3).
- All seven cursors: recolored Adwaita cursor artwork by the [GNOME Project](https://www.gnome.org/), CC BY-SA 3.0; original shapes, modified colors, original notices included in archive. Modifications distributed under the same CC BY-SA license.
- [Space Grotesk](https://github.com/floriankarsten/space-grotesk) and [JetBrains Nerd Font](https://github.com/ryanoasis/nerd-fonts) v3.5.1: OFL notices included beside fonts; non-Mono variant intentional.
- [Rewaita](https://github.com/swordpuffin/rewaita) handles GTK theming. Extensions are installed directly from [GNOME Extensions](https://extensions.gnome.org/), under their respective upstream licenses, not republished here.

Third-party assets retain their original licenses; the MIT license applies
only to original code and configuration, not third-party artwork/fonts.
