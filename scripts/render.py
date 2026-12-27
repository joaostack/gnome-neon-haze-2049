"""Pure renderers for editor and terminal configuration."""
import json
import re

from scripts.catalog import ASSETS, THEMES, Theme


def patch_jsonc(text, updates, *, remove_matching=False):
    """Replace root-level string settings without stripping existing comments."""
    decoder = json.JSONDecoder()
    # JSONC token scanner: quoted strings, comments, punctuation and scalar tokens.
    scanner = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|[{}\[\]:,]|[^\s{}\[\]:,]+')
    tokens = list(scanner.finditer(text))
    depth, changes, seen, close = 0, [], set(), None
    tokens = [m for m in tokens if not m.group().startswith(("//", "/*"))]
    for i, token in enumerate(tokens):
        s = token.group()
        if s in ("{","["):
            depth += 1
        elif s in ("}","]"):
            depth -= 1
            if depth == 0 and s == "}":
                close = token.start()
        elif depth == 1 and s.startswith('"') and i+2 < len(tokens) and tokens[i+1].group() == ":":
            key = decoder.decode(s)
            if key in updates:
                value = tokens[i+2]
                if remove_matching:
                    if value.group().startswith('"') and decoder.decode(value.group()) in updates[key]:
                        end = value.end()
                        if i+3 < len(tokens) and tokens[i+3].group() == ",":
                            changes.append((tokens[i+3].start(), tokens[i+3].end(), ""))
                        changes.append((token.start(), end, ""))
                    continue
                if not value.group().startswith('"'):
                    raise ValueError(f"Existing {key} is not a string")
                changes.append((value.start(), value.end(), json.dumps(updates[key])))
                seen.add(key)
    if close is None:
        raise ValueError("Expected JSONC object")
    missing = {k:v for k,v in updates.items() if k not in seen}
    if missing and not remove_matching:
        prior = [m for m in tokens if m.end() <= close]
        comma = "" if prior[-1].group() in ("{", ",") else ","
        block = comma + "\n" + ",\n".join("  "+json.dumps(k)+": "+json.dumps(v) for k,v in missing.items()) + "\n"
        changes.append((close, close, block))
    for a,b,value in sorted(changes, reverse=True):
        text = text[:a] + value + text[b:]
    if remove_matching and changes:
        # The last removed property may leave a comma after an earlier property.
        remaining = [m for m in scanner.finditer(text) if not m.group().startswith(("//", "/*"))]
        if len(remaining) > 1 and remaining[-2].group() == ",":
            comma = remaining[-2]
            text = text[:comma.start()] + text[comma.end():]
    return text


def developer_palette(theme):
    def blend(percent):
        base = bytes.fromhex(theme.bg[1:])
        accent = bytes.fromhex(theme.accent[1:])
        return "#" + bytes((a * (100 - percent) + b * percent) // 100
                           for a, b in zip(base, accent)).hex()

    palette = {
        "bg": theme.bg, "surface": blend(7), "card": blend(19), "border": blend(47),
        "fg": "#e6ebf0", "muted": "#9aaabd", "amber": theme.accent, "cyan": theme.highlight,
        "pink": "#e6a1d5", "red": "#ff788c", "green": "#a8d7a2", "blue": "#98c5ff",
    }
    if theme.name in {"cipher", "trace", "red", "slate", "cobalt", "alpine",
                      "walnut", "harbor", "oxford", "shoji", "span"}:
        palette.update(pink="#cbb2cc", red="#f18e94", green="#a8cbb1", blue="#9dbce0")
    return palette


def render_developer(theme, name, original):
    source = (ASSETS / "developer" / name).read_text(encoding="utf-8")
    colors = developer_palette(theme)
    if name == "config.jsonc":
        if original.startswith("// NEON HAZE 2049") and "$4ONLINE" in original:
            # Without snapshots, the current file may already use a different preset.
            badge = re.search(r"\$2([A-Z]+) +\$3//", original)
            previous = badge[1].lower() if badge else "noir"
            old_theme = Theme(previous if previous in THEMES else "classic")
            previous_colors = developer_palette(old_theme)
            if "$3//  $4ONLINE" in original:
                previous_colors.update(muted="#647186", pink="#db96cc", red="#ef6b81")

            def rgb(value):
                return ";".join(map(str, bytes.fromhex(value[1:])))

            for key, old in previous_colors.items():
                original = original.replace(old, colors[key]).replace("38;2;" + rgb(old), "38;2;" + rgb(colors[key]))
            label = "NOIR" if theme.name == "classic" else theme.name.upper()
            source = re.sub(r"\$2[A-Z]+ +\$3// +\$4ONLINE", f"$2{label:<6} $3// $4ONLINE", original)
            return re.sub(r"(?:NEON HAZE|" + re.escape(old_theme.label.upper()) + r") / 2049",
                          theme.label.upper() + " / 2049", source)
        return (source.replace("@LABEL@", theme.label.upper()).replace("@ACCENT@", theme.accent)
                .replace("@HIGHLIGHT@", theme.highlight).replace("@MUTED@", colors["muted"])
                .replace("@FG@", colors["fg"]))
    if name == "starship.toml":
        palette = "\n".join(f'{key} = "{value}"' for key, value in colors.items())
        # Keep existing Neon Haze layouts, including custom modules and timeouts.
        section = r"(?ms)^\[palettes\.neon_haze\][^\n]*\n.*?(?=^\[|\Z)"
        if re.search(r'(?m)^palette\s*=\s*["\']neon_haze["\']', original) and re.search(section, original):
            def recolor(match):
                def replace(item):
                    key = item[1]
                    return f'{key} = "{colors[key]}"' if key in colors else item[0]
                return re.sub(r'(?m)^(\w+)\s*=\s*["\']#[0-9a-fA-F]{6}["\']', replace, match[0])
            return re.sub(r"◈ [A-Z]+\]", "◈ " + theme.label.split()[0].upper() + "]", re.sub(section, recolor, original), count=1)
        source = source.replace("@BADGE@", theme.label.split()[0].upper())
    else:
        palette = "\n".join(f'  {key} = "{value}",' for key, value in colors.items())
    return source.replace("@LABEL@", theme.label).replace("@PALETTE@", palette)
