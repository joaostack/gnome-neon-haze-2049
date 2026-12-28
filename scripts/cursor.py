"""Persist cursor lookup on native Xcursor and sandboxed clients."""
import ast
import configparser
import json
import shutil


FLATPAK_PATH = ("/run/host/user-share/icons:/run/host/share/icons:"
                "~/.icons:/app/share/icons:/usr/share/icons:/usr/share/pixmaps:/usr/share/runtime/share/icons")


def journal(app):
    return app.STATE / "neon-haze-2049/cursor-settings.json"


def targets(app):
    return {
        "native": (app.DATA / "icons/default/index.theme", "Icon Theme"),
        "flatpak": (app.DATA / "flatpak/overrides/global", "Environment"),
    }


def files(app):
    yield targets(app)["native"][0]
    yield journal(app)


def values(text, section):
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.optionxform = str
    cfg.read_string(text)
    return dict(cfg.items(section)) if cfg.has_section(section) else {}


def edit(text, section, changes):
    """Update only named keys, retaining other sections, comments and permissions."""
    values(text, section)  # Fail before touching malformed or duplicate keys.
    lines = text.splitlines(keepends=True)
    active = False
    found = False
    pending = dict(changes)
    result = []

    def flush():
        for key, value in pending.items():
            if value is not None:
                if result and not result[-1].endswith("\n"):
                    result[-1] += "\n"
                result.append(f"{key}={value}\n")
        pending.clear()

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if active:
                flush()
            active = stripped == f"[{section}]"
            found |= active
        if active and "=" in line and not stripped.startswith(("#", ";", "[")):
            key = line.partition("=")[0].strip()
            if key in pending:
                value = pending.pop(key)
                if value is not None:
                    result.append(f"{key}={value}\n")
                continue
        result.append(line)
    if active:
        flush()
    elif not found and any(value is not None for value in pending.values()):
        if result and not result[-1].endswith("\n"):
            result[-1] += "\n"
        result.append(f"[{section}]\n")
        flush()
    return "".join(result)


def read_journal(app):
    path = journal(app)
    app.require_managed(path, file_only=True)
    return json.loads(path.read_text()) if path.is_file() else {}


def apply(app, interface):
    theme = ast.literal_eval(interface["cursor-theme"])
    size = str(int(interface["cursor-size"]))
    if not (app.DATA / "icons" / theme / "cursors/left_ptr").is_file():
        print("  Cursor assets missing; skipping compatibility settings.")
        return
    desired = {"native": {"Inherits": theme}}
    if shutil.which("flatpak"):
        desired["flatpak"] = {"XCURSOR_THEME": theme, "XCURSOR_SIZE": size,
                              "XCURSOR_PATH": FLATPAK_PATH}
    record = read_journal(app)
    for name, changes in desired.items():
        path, section = targets(app)[name]
        try:
            app.require_managed(path, file_only=True)
        except ValueError:
            print("  Preserved redirected cursor setting:", path)
            continue
        text = path.read_text() if path.is_file() else ""
        current = values(text, section)
        saved = record.setdefault(name, {})
        if name == "flatpak":
            existing = current.get("XCURSOR_PATH", "")
            # Keep custom search locations as well as all standard runtime paths.
            changes["XCURSOR_PATH"] = ":".join(dict.fromkeys(
                part for part in (FLATPAK_PATH + ":" + existing).split(":") if part))
        for key, value in changes.items():
            previous = saved.get(key)
            if previous is None or current.get(key) != previous["installed"]:
                saved[key] = {"original": current.get(key), "installed": value}
            else:
                previous["installed"] = value
        app.write(journal(app), json.dumps(record, indent=2) + "\n")
        updated = edit(text, section, changes)
        if updated != text:
            app.write(path, updated)
    print("  Cursor lookup configured for native apps and Flatpak. Restart apps.")


def clean(app):
    record = read_journal(app)
    for name, (path, section) in targets(app).items():
        if name not in record:
            continue
        try:
            app.require_managed(path, file_only=True)
        except ValueError:
            print("  Preserved redirected cursor setting:", path)
            continue
        if not path.is_file():
            continue
        text = path.read_text()
        current = values(text, section)
        changes = {key: state["original"] for key, state in record[name].items()
                   if current.get(key) == state["installed"]}
        updated = edit(text, section, changes)
        if updated != text:
            # Do not delete a user's other settings or an independently modified key.
            if updated.strip() == f"[{section}]":
                app.archive_theme_file(path)
            else:
                app.write(path, updated)
    if record:
        app.archive_theme_file(journal(app))
