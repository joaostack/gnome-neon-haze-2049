"""Review and run one dashboard operation at a time."""
import asyncio
import configparser
import datetime
import io
import subprocess
import sys
from contextlib import nullcontext, redirect_stdout

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Static

from scripts import install, snapshots
from scripts.catalog import ROOT

KEYWORDS = {"restore": "RESTORE", "clean": "DELETE", "uninstall": "UNINSTALL"}


class Review(ModalScreen):
    BINDINGS = (("escape", "back", "Back"),)

    def __init__(self, args, dry_run):
        super().__init__()
        self.args = args
        self.command = "clean" if args == ["backup", "--clean"] else args[0]
        self.read_only = self.command in ("doctor", "preview")
        self.simulate = dry_run
        self.keyword = KEYWORDS.get(self.command)
        self.busy = False
        self.plan = ""

    def compose(self) -> ComposeResult:
        with Vertical(classes="card"):
            yield Static("Review", id="status")
            with VerticalScroll():
                yield Static("neon " + " ".join(self.args), markup=False, classes="subtitle")
                yield Static("Preparing…", id="output", markup=False)
            if self.keyword:
                yield Input(placeholder=f"Type {self.keyword} to confirm", id="token", disabled=True)
            with Horizontal(classes="actions"):
                yield Button("Back", id="back")
                yield Button("Confirm", id="confirm", variant="primary", disabled=True)

    def on_mount(self):
        self.query_one("#confirm").display = False
        if self.keyword:
            self.query_one("#token").display = False
        self.execute(True)

    def action_back(self):
        if not self.busy:
            self.dismiss()

    def on_button_pressed(self, event):
        event.stop()
        if self.busy:
            return
        if event.button.id == "back":
            self.action_back()
        elif event.button.id == "confirm" and self.plan:
            if self.keyword and self.query_one(Input).value != self.keyword:
                self.notify(f"Type {self.keyword} exactly.", severity="warning")
                return
            self.execute(False)

    def guarded(self):
        # Recheck the exact files shown during review before any destructive write.
        output = io.StringIO()

        def confirm(_message):
            expected = self.plan.removesuffix("No changes made.\n")
            if self.command != "uninstall" and output.getvalue() != expected:
                raise ValueError("The plan changed. Go back and review again.")
            return self.query_one(Input).value

        with redirect_stdout(output):
            if self.command == "clean":
                install.clean_backups(False, prompt=confirm)
            else:
                install.STAMP = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                install.BACKUP = install.STATE / "neon-haze-2049/backups" / install.STAMP
                if self.command == "restore":
                    snapshots.restore(self.args[1], False, prompt=confirm)
                else:
                    install.uninstall(False, prompt=confirm)
        return 0, output.getvalue()

    async def run_command(self, review):
        argv = [sys.executable, str(ROOT / "neon"), *self.args]
        if review and not self.read_only:
            argv.append("--dry-run")
        if not review and self.keyword:
            with self.app.suspend() if self.command == "uninstall" else nullcontext():
                return self.guarded()
        if not review and self.command == "install" and "--browsers-only" not in argv:
            with self.app.suspend():
                process = await asyncio.create_subprocess_exec(*argv)
                code = await process.wait()
            if code == install.PARTIAL:
                return code, "Some GSettings keys were skipped. Review the installer warnings."
            return code, f"Installer exited with status {code}."
        process = await asyncio.create_subprocess_exec(
            *argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        data, _ = await process.communicate()
        return process.returncode, data.decode(errors="replace")

    @work
    async def execute(self, review):
        self.busy = True
        status = self.query_one("#status", Static)
        output = self.query_one("#output", Static)
        button = self.query_one("#confirm", Button)
        button.disabled = True
        button.display = False
        status.update("Preparing…" if review else "Running…")
        if self.keyword:
            self.query_one(Input).disabled = True
        try:
            code, message = await self.run_command(review)
        except (OSError, ValueError, RuntimeError, configparser.Error, subprocess.SubprocessError, SystemExit) as error:
            code, message = 1, str(error)
        finally:
            self.busy = False
        output.update(message or "Done.")
        if code == install.PARTIAL:
            status.update("[#ffb86c]Partially applied[/]")
        elif code:
            status.update("[#ff818d]Needs attention[/]")
        elif review and not self.read_only and not self.simulate:
            self.plan = message
            status.update("[#ffb86c]Review changes[/]")
            if self.keyword:
                field = self.query_one(Input)
                field.disabled = False
                field.display = True
                field.focus()
            button.display = True
            button.disabled = False
        else:
            status.update("Simulation complete" if self.simulate and not self.read_only else "Complete")
