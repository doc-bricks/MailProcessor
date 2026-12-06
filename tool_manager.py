"""Tool discovery, registration and launch management."""

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlparse

import config as cfg_module
from config import AppConfig, ToolConfig


# Local dir for tools downloaded from GitHub
_DOWNLOAD_DIR = cfg_module.app_data_dir() / "tools"

# Static metadata for the three supported tools
TOOL_DEFINITIONS: dict[str, dict] = {
    "universal_mail_cleaner": {
        "display_name": "Universal Mail Cleaner",
        "name_key": "tool_umc_name",
        "desc_key": "tool_umc_desc",
        "main_scripts": ["mail_imap_cleaner_v1.py", "main.py"],
        "folder_hints": ["REL-PUB_UniversalMailCleaner", "RDY_UniversalMailCleaner", "UniversalMailCleaner"],
        "github_repo": "doc-bricks/UniversalMailCleaner",
    },
    "universal_docs_grabber": {
        "display_name": "Universal Docs Grabber",
        "name_key": "tool_udg_name",
        "desc_key": "tool_udg_desc",
        "main_scripts": ["UniversalDocsGrabberV1.py", "main.py"],
        "folder_hints": ["REL-PUB_UniversalDocsGrabber", "RDY_UniversalDocsGrabber", "UniversalDocsGrabber"],
        "github_repo": "doc-bricks/UniversalDocsGrabber",
    },
    "universal_invoice_mail": {
        "display_name": "Universal Invoice Mail",
        "name_key": "tool_uim_name",
        "desc_key": "tool_uim_desc",
        "main_scripts": ["UniversalInvoiceMail.py", "main.py"],
        "folder_hints": ["REL-PUB_UniversalInvoiceMail", "RDY_UniversalInvoiceMail", "UniversalInvoiceMail"],
        "github_repo": "doc-bricks/UniversalInvoiceMail",
    },
}

# Where to look for tools
_SCAN_ROOTS = [
    Path(__file__).parent.parent,          # MAIL/
    Path(__file__).parent.parent.parent,   # .SOFTWARE/
    _DOWNLOAD_DIR,                         # downloaded via GitHub installer
]


def _is_valid_https_url(url: str) -> bool:
    """Release archives contain runnable scripts, so only HTTPS is accepted."""
    parsed = urlparse(url.strip())
    return parsed.scheme.lower() == "https" and bool(parsed.netloc)


def _same_path(left: Path, right: Path) -> bool:
    try:
        return left.resolve(strict=False) == right.resolve(strict=False)
    except Exception:
        return left == right


def _iter_scan_candidates(root: Path, folder_hints: list[str]):
    seen: set[str] = set()

    def register(path: Path):
        try:
            key = str(path.resolve(strict=False))
        except Exception:
            key = str(path)
        if key in seen or not path.is_dir():
            return None
        seen.add(key)
        return path

    for folder_name in folder_hints:
        candidate = register(root / folder_name)
        if candidate is not None:
            yield candidate

    if not _same_path(root, _DOWNLOAD_DIR):
        return

    # iterdir() kann auf gesperrten Pfaden (z. B. OneDrive-Sync, fehlende Rechte)
    # PermissionError / OSError werfen — eng fangen, damit scan() nicht abbricht.
    try:
        tool_dir_list = list(root.iterdir())
    except (PermissionError, OSError):
        return

    for tool_dir in tool_dir_list:
        if not tool_dir.is_dir():
            continue

        candidate = register(tool_dir)
        if candidate is not None:
            yield candidate

        extracted_dir = register(tool_dir / "extracted")
        if extracted_dir is not None:
            yield extracted_dir
            try:
                children = list(extracted_dir.iterdir())
            except (PermissionError, OSError):
                continue
            for child in children:
                nested = register(child)
                if nested is not None:
                    yield nested


def _python_interpreter() -> Optional[str]:
    """Return an interpreter that can execute tool scripts."""
    if not getattr(sys, "frozen", False):
        return sys.executable

    for candidate in ("pythonw", "python", "py"):
        resolved = shutil.which(candidate)
        if resolved:
            return resolved

    return None


class ToolManager:
    def __init__(self, app_config: AppConfig):
        self.cfg = app_config

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------

    def scan(self) -> dict[str, Optional[tuple[str, str]]]:
        """Scan for installed tools. Returns {tool_id: (folder, script) | None}."""
        results: dict[str, Optional[tuple[str, str]]] = {}
        for tool_id, meta in TOOL_DEFINITIONS.items():
            found = self._find_tool(meta["folder_hints"], meta["main_scripts"])
            results[tool_id] = found
        return results

    def _find_tool(self, folder_hints: list[str], scripts: list[str]) -> Optional[tuple[str, str]]:
        for root in _SCAN_ROOTS:
            if not root.exists():
                continue
            for candidate in _iter_scan_candidates(root, folder_hints):
                for script in scripts:
                    script_path = candidate / script
                    if script_path.is_file():
                        return str(candidate), script
        return None

    def apply_scan_results(self, results: dict[str, Optional[tuple[str, str]]]) -> list[str]:
        """Register newly discovered tools or update tools with broken paths.

        Returns list of newly found or healed tool IDs.
        """
        added = []
        for tool_id, found in results.items():
            if found is None:
                continue
            folder, script = found
            tool_cfg = self.cfg.get_tool(tool_id)
            if not tool_cfg.enabled or not self.is_path_valid(tool_id):
                tool_cfg.enabled = True
                tool_cfg.path = folder
                tool_cfg.main_script = script
                tool_cfg.installed_by = "scan"
                added.append(tool_id)
        return added

    # ------------------------------------------------------------------
    # Registration (manual)
    # ------------------------------------------------------------------

    def register(self, tool_id: str, folder: str, script_name: str,
                 installed_by: str = "manual") -> bool:
        """Register a tool by explicit path. Returns False if script not found or is not a file."""
        script_path = Path(folder) / script_name
        if not script_path.is_file():
            return False
        t = self.cfg.get_tool(tool_id)
        t.enabled = True
        t.path = folder
        t.main_script = script_name
        t.installed_by = installed_by
        return True

    def register_from_script_path(self, tool_id: str, script_path: str,
                                  installed_by: str = "manual") -> bool:
        """Register a tool by giving the path to its main script or containing folder."""
        p = Path(script_path)
        if not p.exists():
            return False
        if p.is_dir():
            script_name = self.find_script_in_folder(str(p), tool_id)
            if not script_name:
                return False
            return self.register(tool_id, str(p), script_name, installed_by)
        if not p.is_file():
            return False
        return self.register(tool_id, str(p.parent), p.name, installed_by)

    def unregister(self, tool_id: str) -> None:
        """Remove a tool registration (does NOT delete any files)."""
        if tool_id in self.cfg.tools:
            self.cfg.tools[tool_id] = ToolConfig()

    # ------------------------------------------------------------------
    # Launch
    # ------------------------------------------------------------------

    def launch(self, tool_id: str) -> Optional[str]:
        """Start a tool in a new process. Returns error message or None."""
        t = self.cfg.tools.get(tool_id)
        if not t or not t.enabled or not t.path or not t.main_script:
            return "Tool not configured"
        script = Path(t.path) / t.main_script
        if not script.is_file():
            return f"Script not found: {script}"
        interpreter = _python_interpreter()
        if not interpreter:
            return "Python interpreter not found"
        try:
            # Auf Windows muss PYTHONIOENCODING gesetzt sein, damit Sub-Skripte
            # nicht-ASCII-Ausgaben ohne cp1252-Fehler schreiben können.
            env = dict(os.environ)
            env.setdefault("PYTHONIOENCODING", "utf-8")
            subprocess.Popen(
                [interpreter, str(script)],
                cwd=str(script.parent),
                env=env,
            )
            return None
        except Exception as e:
            return str(e)

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def active_tools(self) -> list[str]:
        return [tid for tid, t in self.cfg.tools.items() if t.enabled and t.path]

    def tool_display_name(self, tool_id: str) -> str:
        from i18n import tr
        meta = TOOL_DEFINITIONS.get(tool_id, {})
        return tr(meta.get("name_key", tool_id))

    def tool_description(self, tool_id: str) -> str:
        from i18n import tr
        meta = TOOL_DEFINITIONS.get(tool_id, {})
        return tr(meta.get("desc_key", ""))

    def is_path_valid(self, tool_id: str) -> bool:
        t = self.cfg.tools.get(tool_id)
        if not t or not t.path or not t.main_script:
            return False
        return (Path(t.path) / t.main_script).is_file()

    @staticmethod
    def find_script_in_folder(folder: str, tool_id: str) -> Optional[str]:
        """Given a folder, try to find the main script for tool_id."""
        meta = TOOL_DEFINITIONS.get(tool_id)
        if not meta:
            return None
        p = Path(folder)
        for script in meta["main_scripts"]:
            if (p / script).is_file():
                return script
        return None

    # ------------------------------------------------------------------
    # GitHub installer
    # ------------------------------------------------------------------

    def fetch_latest_version(self, tool_id: str) -> Optional[str]:
        """Query GitHub API for the latest release tag. Returns e.g. 'v1.2.0' or None."""
        meta = TOOL_DEFINITIONS.get(tool_id)
        if not meta or not meta.get("github_repo"):
            return None
        url = f"https://api.github.com/repos/{meta['github_repo']}/releases/latest"
        try:
            req = urllib.request.Request(
                url,
                headers={"Accept": "application/vnd.github+json", "User-Agent": "MailProcessor/1.0"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode()).get("tag_name")
        except Exception:
            return None

    def download_tool(self, tool_id: str,
                      progress_cb: Optional[Callable[[int], None]] = None) -> Optional[str]:
        """Download latest release ZIP from GitHub, extract, and register.

        Returns None on success or an error message string.
        progress_cb receives integer 0-100 during download.
        """
        meta = TOOL_DEFINITIONS.get(tool_id)
        if not meta or not meta.get("github_repo"):
            return "No GitHub repo configured for this tool"
        repo = meta["github_repo"]

        # Validate the local destination before making any network request.
        dest_dir = _DOWNLOAD_DIR / tool_id
        for candidate in (dest_dir, *dest_dir.parents):
            try:
                destination_stat = candidate.stat()
            except FileNotFoundError:
                continue
            except OSError as exc:
                return f"Download error: cannot prepare destination: {exc}"
            if not stat.S_ISDIR(destination_stat.st_mode):
                return (
                    "Download error: cannot prepare destination: "
                    f"not a directory: {candidate}"
                )
            break

        # Fetch release metadata
        api_url = f"https://api.github.com/repos/{repo}/releases/latest"
        try:
            req = urllib.request.Request(
                api_url,
                headers={"Accept": "application/vnd.github+json", "User-Agent": "MailProcessor/1.0"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                release = json.loads(resp.read().decode())
        except Exception as exc:
            return f"GitHub API error: {exc}"

        zipball_url: Optional[str] = release.get("zipball_url")
        tag: str = release.get("tag_name", "latest")
        if not isinstance(zipball_url, str) or not zipball_url:
            return "No zipball_url in release info"
        zipball_url = zipball_url.strip()
        if not _is_valid_https_url(zipball_url):
            return "Download error: invalid release archive URL"

        # Prepare download directory
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            # The worker must always return an error so the installer can emit
            # its completion signal instead of leaving the wizard blocked.
            return f"Download error: cannot prepare destination: {exc}"
        safe_tag = re.sub(r'[\\/:*?"<>|\s]+', '_', tag).strip('._') or "latest"
        zip_path = dest_dir / f"{safe_tag}.zip"

        # Stream download with progress
        try:
            req = urllib.request.Request(zipball_url, headers={"User-Agent": "MailProcessor/1.0"})
            with urllib.request.urlopen(req, timeout=120) as resp, open(zip_path, "wb") as fh:
                total = int(resp.headers.get("Content-Length") or 0)
                downloaded = 0
                while chunk := resp.read(8192):
                    fh.write(chunk)
                    downloaded += len(chunk)
                    if progress_cb and total > 0:
                        progress_cb(min(99, int(downloaded * 100 / total)))
        except Exception as exc:
            try:
                zip_path.unlink(missing_ok=True)
            except OSError:
                pass
            return f"Download error: {exc}"

        # Extract archive
        extract_root = dest_dir / "extracted"
        if extract_root.exists():
            shutil.rmtree(extract_root, ignore_errors=True)
        extract_root.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(zip_path, "r") as zf:
                resolved_extract_root = extract_root.resolve()
                for member in zf.infolist():
                    if stat.S_ISLNK(member.external_attr >> 16):
                        return f"Extract error: unsafe archive entry {member.filename}"
                    member_target = (extract_root / member.filename).resolve()
                    if not (member_target == resolved_extract_root or resolved_extract_root in member_target.parents):
                        return f"Extract error: unsafe archive entry {member.filename}"
                zf.extractall(extract_root)
        except Exception as exc:
            return f"Extract error: {exc}"

        # 1. Check extract_root directly (flat archives without wrapper directory)
        script = self.find_script_in_folder(str(extract_root), tool_id)
        if script:
            self.register(tool_id, str(extract_root), script, installed_by="github")
            if progress_cb:
                progress_cb(100)
            return None

        # 2. Check direct subdirectories (standard GitHub zipball prefix dir)
        for child in extract_root.iterdir():
            if not child.is_dir():
                continue
            script = self.find_script_in_folder(str(child), tool_id)
            if script:
                self.register(tool_id, str(child), script, installed_by="github")
                if progress_cb:
                    progress_cb(100)
                return None

            # 3. Check nested subdirectories (e.g. repo-tag/src or repo-tag/tool_name)
            try:
                for subchild in child.iterdir():
                    if not subchild.is_dir():
                        continue
                    script = self.find_script_in_folder(str(subchild), tool_id)
                    if script:
                        self.register(tool_id, str(subchild), script, installed_by="github")
                        if progress_cb:
                            progress_cb(100)
                        return None
            except (PermissionError, OSError):
                continue

        return "Could not find main script in downloaded archive"

    # ------------------------------------------------------------------
    # Version helper
    # ------------------------------------------------------------------

    def tool_version(self, tool_id: str) -> str:
        """Read the latest version from the tool's CHANGELOG.md.

        Returns e.g. 'v1.2.0' or empty string if not found.
        """
        t = self.cfg.tools.get(tool_id)
        if not t or not t.path:
            return ""
        changelog = Path(t.path) / "CHANGELOG.md"
        if not changelog.exists():
            return ""
        try:
            text = changelog.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"##\s*\[?v?(\d+\.\d+\.\d+)\]?", text)
            return f"v{m.group(1)}" if m else ""
        except Exception:
            return ""
