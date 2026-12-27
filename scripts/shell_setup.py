"""Install missing shell tools without running remote installer scripts."""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from pathlib import Path

MANAGERS = {
    "apt-get": ("install", "-y", "--no-remove"),
    "dnf": ("install", "-y"),
    "pacman": ("-S", "--needed", "--noconfirm"),
    "zypper": ("--non-interactive", "install"),
    "apk": ("add",),
    "xbps-install": ("-y",),
}
REPOS = {"starship": "starship/starship", "eza": "eza-community/eza"}
PLUGINS = ("zsh-autosuggestions", "zsh-syntax-highlighting")


def release_name(tool, machine):
    arch = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    if tool == "starship":
        arch = {"armv7l": "arm", "armv6l": "arm", "riscv64": "riscv64gc"}.get(arch, arch)
        suffix = "musleabihf" if arch == "arm" else "musl"
        return f"starship-{arch}-unknown-linux-{suffix}.tar.gz"
    suffix = "musl" if arch == "x86_64" else "gnu"
    return f"eza_{arch}-unknown-linux-{suffix}.tar.gz"


def install_release(tool, bindir):
    repo = REPOS[tool]
    name = release_name(tool, platform.machine())
    with urllib.request.urlopen(f"https://api.github.com/repos/{repo}/releases/latest", timeout=30) as response:
        assets = json.load(response)["assets"]
    asset = next((item for item in assets if item["name"] == name), None)
    if not asset or not asset.get("digest"):
        raise SystemExit(f"No verified release for {name}. Install {tool} with your distribution.")
    url = asset["browser_download_url"]
    if not url.startswith(f"https://github.com/{repo}/releases/download/"):
        raise SystemExit(f"Unexpected release URL for {tool}")
    bindir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=bindir) as temp:
        archive = Path(temp) / name
        with urllib.request.urlopen(url, timeout=90) as response, archive.open("wb") as out:
            shutil.copyfileobj(response, out)
        if "sha256:" + hashlib.sha256(archive.read_bytes()).hexdigest() != asset["digest"]:
            raise SystemExit(f"Checksum mismatch for {name}")
        binary = Path(temp) / tool
        with tarfile.open(archive) as tar:
            member = next((item for item in tar if item.isfile() and Path(item.name).name == tool), None)
            if not member:
                raise SystemExit(f"Missing executable in {name}")
            with tar.extractfile(member) as src, binary.open("wb") as out:
                shutil.copyfileobj(src, out)
        binary.chmod(0o755)
        subprocess.run([str(binary), "--version"], check=True)
        os.link(binary, bindir / tool)


def clone_missing(repo, target, entry):
    if (target / entry).is_file():
        return
    if target.exists() or target.is_symlink():
        raise SystemExit(f"Existing directory is incomplete: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "--depth=1", f"https://github.com/{repo}.git", str(target)], check=True)


def install():
    if os.geteuid() == 0:
        raise SystemExit("Run as a normal user.")
    bindir = Path.home() / ".local/bin"
    previous = os.environ["PATH"]
    try:
        os.environ["PATH"] = str(bindir) + os.pathsep + previous
        _install(bindir)
    finally:
        os.environ["PATH"] = previous


def _install(bindir):
    manager = next((name for name in MANAGERS if shutil.which(name)), None) if shutil.which("sudo") else None
    missing = [cmd for cmd in ("git", "zsh") if not shutil.which(cmd)]
    if missing:
        if not manager:
            raise SystemExit("Install Git and Zsh or provide sudo and a supported package manager. Missing: " + ", ".join(missing))
        subprocess.run(["sudo", manager, *MANAGERS[manager], *missing], check=True)
    for tool in REPOS:
        if shutil.which(tool):
            continue
        if manager:
            subprocess.run(["sudo", manager, *MANAGERS[manager], tool], check=False)
        if not shutil.which(tool):
            install_release(tool, bindir)
    root = Path(os.environ.get("ZSH") or Path.home() / ".oh-my-zsh")
    custom = Path(os.environ.get("ZSH_CUSTOM") or root / "custom")
    clone_missing("ohmyzsh/ohmyzsh", root, "oh-my-zsh.sh")
    for plugin in PLUGINS:
        entry = plugin + ".plugin.zsh"
        if not (root / "plugins" / plugin / entry).is_file():
            clone_missing("zsh-users/" + plugin, custom / "plugins" / plugin, entry)
