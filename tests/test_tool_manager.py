"""Tests for tool_manager.py — scan, register/unregister, version, path validation."""
from pathlib import Path

import pytest

from config import AppConfig
from tool_manager import ToolManager


@pytest.fixture
def cfg():
    return AppConfig()


@pytest.fixture
def tm(cfg):
    return ToolManager(cfg)


def test_scan_finds_nothing(tm, tmp_path, monkeypatch):
    """scan() returns None for all tools when directories are empty."""
    import tool_manager
    monkeypatch.setattr(tool_manager, "_SCAN_ROOTS", [tmp_path])
    results = tm.scan()
    assert all(v is None for v in results.values())
    assert set(results.keys()) == {"universal_mail_cleaner", "universal_docs_grabber", "universal_invoice_mail"}


def test_register_success(tmp_path, tm):
    """register() sets ToolConfig and is_path_valid returns True."""
    folder = tmp_path / "MyTool"
    folder.mkdir()
    script = folder / "main.py"
    script.write_text("# dummy", encoding="utf-8")

    result = tm.register("universal_mail_cleaner", str(folder), "main.py", "test")
    assert result is True
    assert tm.is_path_valid("universal_mail_cleaner")


def test_register_missing_script(tmp_path, tm):
    """register() returns False when the script does not exist."""
    folder = tmp_path / "MyTool"
    folder.mkdir()
    result = tm.register("universal_mail_cleaner", str(folder), "nonexistent.py")
    assert result is False


def test_launch_uses_python_interpreter_when_frozen(tmp_path, tm, monkeypatch):
    """launch() falls back to a real Python interpreter in frozen builds."""
    folder = tmp_path / "MyTool"
    folder.mkdir()
    script = folder / "main.py"
    script.write_text("", encoding="utf-8")

    tm.register("universal_mail_cleaner", str(folder), "main.py")
    monkeypatch.setattr("tool_manager.sys.frozen", True, raising=False)
    monkeypatch.setattr(
        "tool_manager.shutil.which",
        lambda name: r"C:\\Python311\\pythonw.exe" if name == "pythonw" else None,
    )

    captured = {}

    def fake_popen(args, cwd=None, env=None):
        captured["args"] = args
        captured["cwd"] = cwd

    monkeypatch.setattr("tool_manager.subprocess.Popen", fake_popen)

    assert tm.launch("universal_mail_cleaner") is None
    assert captured["args"] == [r"C:\\Python311\\pythonw.exe", str(script)]
    assert captured["cwd"] == str(script.parent)


def test_launch_reports_missing_python_when_frozen(tmp_path, tm, monkeypatch):
    """launch() refuses to use the frozen EXE when no interpreter is available."""
    folder = tmp_path / "MyTool"
    folder.mkdir()
    script = folder / "main.py"
    script.write_text("", encoding="utf-8")

    tm.register("universal_mail_cleaner", str(folder), "main.py")
    monkeypatch.setattr("tool_manager.sys.frozen", True, raising=False)
    monkeypatch.setattr("tool_manager.shutil.which", lambda name: None)

    assert tm.launch("universal_mail_cleaner") == "Python interpreter not found"


def test_unregister_clears_tool(tmp_path, tm):
    """unregister() removes the tool from active_tools."""
    folder = tmp_path / "MyTool"
    folder.mkdir()
    (folder / "main.py").write_text("", encoding="utf-8")
    tm.register("universal_mail_cleaner", str(folder), "main.py")
    assert "universal_mail_cleaner" in tm.active_tools()

    tm.unregister("universal_mail_cleaner")
    assert "universal_mail_cleaner" not in tm.active_tools()


def test_is_path_valid_no_config(tm):
    """is_path_valid returns False when tool is not configured."""
    assert tm.is_path_valid("universal_mail_cleaner") is False


def test_tool_version_no_path(tm):
    """tool_version returns '' when tool has no path."""
    assert tm.tool_version("universal_mail_cleaner") == ""


def test_tool_version_from_changelog(tmp_path, tm):
    """tool_version reads version from CHANGELOG.md."""
    folder = tmp_path / "MyTool"
    folder.mkdir()
    script = folder / "main.py"
    script.write_text("", encoding="utf-8")
    changelog = folder / "CHANGELOG.md"
    changelog.write_text("## [1.3.5] - 2026-05-01\n\n- feature x\n", encoding="utf-8")

    tm.register("universal_mail_cleaner", str(folder), "main.py")
    assert tm.tool_version("universal_mail_cleaner") == "v1.3.5"


def test_tool_version_from_changelog_with_v_prefix(tmp_path, tm):
    """tool_version parses versions formatted with 'v' prefix in CHANGELOG.md."""
    folder = tmp_path / "MyTool"
    folder.mkdir()
    script = folder / "main.py"
    script.write_text("", encoding="utf-8")
    changelog = folder / "CHANGELOG.md"
    changelog.write_text("## [v2.0.1] - 2026-06-01\n\n- feature y\n", encoding="utf-8")

    tm.register("universal_mail_cleaner", str(folder), "main.py")
    assert tm.tool_version("universal_mail_cleaner") == "v2.0.1"


def test_tool_version_no_changelog(tmp_path, tm):
    """tool_version returns '' when CHANGELOG.md is missing."""
    folder = tmp_path / "MyTool"
    folder.mkdir()
    (folder / "main.py").write_text("", encoding="utf-8")
    tm.register("universal_mail_cleaner", str(folder), "main.py")
    assert tm.tool_version("universal_mail_cleaner") == ""


def test_find_script_in_folder(tmp_path):
    """find_script_in_folder locates the correct main script."""
    folder = tmp_path / "ToolFolder"
    folder.mkdir()
    (folder / "UniversalDocsGrabberV1.py").write_text("", encoding="utf-8")
    result = ToolManager.find_script_in_folder(str(folder), "universal_docs_grabber")
    assert result == "UniversalDocsGrabberV1.py"


def test_scan_finds_downloaded_tool_inside_github_extract_dir(tm, tmp_path, monkeypatch):
    """scan() rediscovers tools from the GitHub installer extract layout."""
    import tool_manager

    download_root = tmp_path / "downloads"
    extracted = (
        download_root
        / "universal_mail_cleaner"
        / "extracted"
        / "doc-bricks-UniversalMailCleaner-abc123"
    )
    extracted.mkdir(parents=True)
    (extracted / "mail_imap_cleaner_v1.py").write_text("# demo", encoding="utf-8")

    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)
    monkeypatch.setattr(tool_manager, "_SCAN_ROOTS", [download_root])

    results = tm.scan()

    assert results["universal_mail_cleaner"] == (
        str(extracted),
        "mail_imap_cleaner_v1.py",
    )


def test_download_dir_falls_back_to_home_when_localappdata_is_relative(monkeypatch):
    import importlib
    import tool_manager

    monkeypatch.setenv("LOCALAPPDATA", "relative-localappdata")
    reloaded = importlib.reload(tool_manager)

    assert reloaded._DOWNLOAD_DIR == Path.home() / "MailProcessor" / "tools"


def test_scan_handles_permission_error_in_download_dir(tm, tmp_path, monkeypatch):
    """scan() gibt None zurück wenn iterdir() im Download-Ordner PermissionError wirft."""
    import tool_manager

    download_root = tmp_path / "downloads"
    download_root.mkdir()

    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)
    monkeypatch.setattr(tool_manager, "_SCAN_ROOTS", [download_root])

    original_iterdir = Path.iterdir

    def patched_iterdir(self):
        if self.resolve(strict=False) == download_root.resolve(strict=False):
            raise PermissionError("Zugriff verweigert (simuliert)")
        return original_iterdir(self)

    monkeypatch.setattr(Path, "iterdir", patched_iterdir)

    # Vor dem Fix: PermissionError propagiert → scan() stürzt ab.
    # Nach dem Fix: scan() fängt den Fehler ab und liefert None für alle Tools.
    results = tm.scan()
    assert all(v is None for v in results.values())


def test_launch_sets_pythonioencoding_in_subprocess_env(tmp_path, tm, monkeypatch):
    """launch() übergibt PYTHONIOENCODING=utf-8 an die Subprozess-Umgebung."""
    folder = tmp_path / "MyTool"
    folder.mkdir()
    script = folder / "main.py"
    script.write_text("", encoding="utf-8")

    tm.register("universal_mail_cleaner", str(folder), "main.py")

    captured = {}

    def fake_popen(args, cwd=None, env=None):
        captured["env"] = env

    monkeypatch.setattr("tool_manager.subprocess.Popen", fake_popen)

    result = tm.launch("universal_mail_cleaner")
    assert result is None
    assert captured.get("env") is not None, "env wurde nicht an Popen übergeben"
    assert captured["env"].get("PYTHONIOENCODING") == "utf-8"


def test_download_tool_prevents_zip_slip(tm, tmp_path, monkeypatch):
    """download_tool() detects and rejects zip entries attempting path traversal."""
    import io
    import json
    import zipfile
    import tool_manager

    download_root = tmp_path / "downloads"
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)

    # Create in-memory zip with traversal member
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w") as zf:
        zf.writestr("../evil.txt", "malicious content")
    zip_bytes = zip_buffer.getvalue()

    fake_release = {
        "tag_name": "v1.0.0",
        "zipball_url": "https://example.com/fake.zip",
    }

    class FakeResponse:
        def __init__(self, data, headers=None):
            self.data = io.BytesIO(data)
            self.headers = headers or {}
        def read(self, size=-1):
            return self.data.read(size)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    def fake_urlopen(req, timeout=None):
        from urllib.parse import urlparse
        url = req.full_url if hasattr(req, "full_url") else req
        if urlparse(url).hostname == "api.github.com":
            return FakeResponse(json.dumps(fake_release).encode("utf-8"))
        return FakeResponse(zip_bytes, {"Content-Length": str(len(zip_bytes))})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    err = tm.download_tool("universal_mail_cleaner")
    assert err is not None
    assert "unsafe archive entry" in err


def test_download_tool_extracts_safe_archive(tm, tmp_path, monkeypatch):
    """download_tool() safely extracts a valid archive and registers the tool."""
    import io
    import json
    import zipfile
    import tool_manager

    download_root = tmp_path / "downloads"
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)

    # Create in-memory zip with valid structure
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w") as zf:
        zf.writestr("UniversalMailCleaner-1.0.0/mail_imap_cleaner_v1.py", "# cleaner script")
    zip_bytes = zip_buffer.getvalue()

    fake_release = {
        "tag_name": "v1.0.0",
        "zipball_url": "https://example.com/fake.zip",
    }

    class FakeResponse:
        def __init__(self, data, headers=None):
            self.data = io.BytesIO(data)
            self.headers = headers or {}
        def read(self, size=-1):
            return self.data.read(size)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    def fake_urlopen(req, timeout=None):
        from urllib.parse import urlparse
        url = req.full_url if hasattr(req, "full_url") else req
        if urlparse(url).hostname == "api.github.com":
            return FakeResponse(json.dumps(fake_release).encode("utf-8"))
        return FakeResponse(zip_bytes, {"Content-Length": str(len(zip_bytes))})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    err = tm.download_tool("universal_mail_cleaner")
    assert err is None
    assert tm.is_path_valid("universal_mail_cleaner")


def test_download_tool_returns_error_when_destination_is_a_file(tm, tmp_path, monkeypatch):
    """A blocked per-tool destination must not crash the installer worker."""
    import tool_manager

    download_root = tmp_path / "downloads"
    download_root.mkdir()
    sentinel = download_root / "universal_mail_cleaner"
    sentinel.write_text("blocked", encoding="utf-8")
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)

    network_calls = []

    def fail_fast_urlopen(*args, **kwargs):
        network_calls.append((args, kwargs))
        raise AssertionError("unexpected network request for an invalid destination")

    monkeypatch.setattr(tool_manager.urllib.request, "urlopen", fail_fast_urlopen)
    err = tm.download_tool("universal_mail_cleaner")

    assert err is not None
    assert err.startswith("Download error: cannot prepare destination:")
    assert network_calls == []
    assert sentinel.read_text(encoding="utf-8") == "blocked"


def test_download_tool_returns_error_when_destination_stat_fails(tm, tmp_path, monkeypatch):
    import tool_manager

    download_root = tmp_path / "downloads"
    download_root.mkdir()
    dest_dir = download_root / "universal_mail_cleaner"
    dest_dir.mkdir()
    sentinel = dest_dir / "keep.txt"
    sentinel.write_text("keep", encoding="utf-8")
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)

    original_stat = Path.stat

    def fail_destination_stat(path, *args, **kwargs):
        if path == dest_dir:
            raise PermissionError("synthetic destination stat failure")
        return original_stat(path, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", fail_destination_stat)
    network_calls = []

    def fail_fast_urlopen(*args, **kwargs):
        network_calls.append((args, kwargs))
        raise AssertionError("unexpected network request after a destination stat failure")

    monkeypatch.setattr(tool_manager.urllib.request, "urlopen", fail_fast_urlopen)
    err = tm.download_tool("universal_mail_cleaner")

    assert err is not None
    assert err.startswith("Download error: cannot prepare destination:")
    assert "synthetic destination stat failure" in err
    assert network_calls == []
    assert sentinel.read_text(encoding="utf-8") == "keep"


def test_download_tool_extracts_flat_archive(tm, tmp_path, monkeypatch):
    """download_tool() extracts flat archives without wrapper folders directly into extract_root."""
    import io
    import json
    import zipfile
    import tool_manager

    download_root = tmp_path / "downloads"
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w") as zf:
        zf.writestr("mail_imap_cleaner_v1.py", "# flat cleaner script")
    zip_bytes = zip_buffer.getvalue()

    fake_release = {
        "tag_name": "v1.1.0",
        "zipball_url": "https://example.com/flat.zip",
    }

    class FakeResponse:
        def __init__(self, data, headers=None):
            self.data = io.BytesIO(data)
            self.headers = headers or {}
        def read(self, size=-1):
            return self.data.read(size)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    def fake_urlopen(req, timeout=None):
        from urllib.parse import urlparse
        url = req.full_url if hasattr(req, "full_url") else req
        if urlparse(url).hostname == "api.github.com":
            return FakeResponse(json.dumps(fake_release).encode("utf-8"))
        return FakeResponse(zip_bytes, {"Content-Length": str(len(zip_bytes))})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    err = tm.download_tool("universal_mail_cleaner")
    assert err is None
    assert tm.is_path_valid("universal_mail_cleaner")
    assert tm.cfg.tools["universal_mail_cleaner"].path == str(download_root / "universal_mail_cleaner" / "extracted")


def test_download_tool_handles_tag_with_slashes(tm, tmp_path, monkeypatch):
    """download_tool() sanitizes release tags containing slashes to avoid FileNotFoundError."""
    import io
    import json
    import zipfile
    import tool_manager

    download_root = tmp_path / "downloads"
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w") as zf:
        zf.writestr("cleaner-v1/mail_imap_cleaner_v1.py", "# script")
    zip_bytes = zip_buffer.getvalue()

    fake_release = {
        "tag_name": "release/v1.2.0",
        "zipball_url": "https://example.com/release.zip",
    }

    class FakeResponse:
        def __init__(self, data, headers=None):
            self.data = io.BytesIO(data)
            self.headers = headers or {}
        def read(self, size=-1):
            return self.data.read(size)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    def fake_urlopen(req, timeout=None):
        from urllib.parse import urlparse
        url = req.full_url if hasattr(req, "full_url") else req
        if urlparse(url).hostname == "api.github.com":
            return FakeResponse(json.dumps(fake_release).encode("utf-8"))
        return FakeResponse(zip_bytes, {"Content-Length": str(len(zip_bytes))})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    err = tm.download_tool("universal_mail_cleaner")
    assert err is None
    assert tm.is_path_valid("universal_mail_cleaner")
    # Verify the zip file name was sanitized
    assert (download_root / "universal_mail_cleaner" / "release_v1.2.0.zip").exists()


def test_download_tool_extracts_nested_directory_archive(tm, tmp_path, monkeypatch):
    """download_tool() locates scripts in nested subdirectories inside extracted archives."""
    import io
    import json
    import zipfile
    import tool_manager

    download_root = tmp_path / "downloads"
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w") as zf:
        zf.writestr("UniversalDocsGrabber-1.0.0/src/UniversalDocsGrabberV1.py", "# nested script")
    zip_bytes = zip_buffer.getvalue()

    fake_release = {
        "tag_name": "v1.0.0",
        "zipball_url": "https://example.com/nested.zip",
    }

    class FakeResponse:
        def __init__(self, data, headers=None):
            self.data = io.BytesIO(data)
            self.headers = headers or {}
        def read(self, size=-1):
            return self.data.read(size)
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass

    def fake_urlopen(req, timeout=None):
        from urllib.parse import urlparse
        url = req.full_url if hasattr(req, "full_url") else req
        if urlparse(url).hostname == "api.github.com":
            return FakeResponse(json.dumps(fake_release).encode("utf-8"))
        return FakeResponse(zip_bytes, {"Content-Length": str(len(zip_bytes))})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    err = tm.download_tool("universal_docs_grabber")
    assert err is None
    assert tm.is_path_valid("universal_docs_grabber")
    assert tm.cfg.tools["universal_docs_grabber"].main_script == "UniversalDocsGrabberV1.py"


def test_apply_scan_results_heals_invalid_path(tm, tmp_path):
    """apply_scan_results() heals tools that are enabled but point to a missing/invalid path."""
    from config import ToolConfig

    # Tool is enabled but configured with non-existent directory
    tm.cfg.tools["universal_mail_cleaner"] = ToolConfig(
        enabled=True,
        path=str(tmp_path / "old_deleted_dir"),
        main_script="mail_imap_cleaner_v1.py",
        installed_by="manual",
    )
    assert not tm.is_path_valid("universal_mail_cleaner")

    # Rescan finds the tool at a new valid location
    new_dir = tmp_path / "new_valid_location"
    new_dir.mkdir()
    (new_dir / "mail_imap_cleaner_v1.py").write_text("# healed", encoding="utf-8")

    scan_res = {"universal_mail_cleaner": (str(new_dir), "mail_imap_cleaner_v1.py")}
    added = tm.apply_scan_results(scan_res)

    assert "universal_mail_cleaner" in added
    assert tm.is_path_valid("universal_mail_cleaner")
    assert tm.cfg.tools["universal_mail_cleaner"].path == str(new_dir)
    assert tm.cfg.tools["universal_mail_cleaner"].installed_by == "scan"


def test_register_and_validity_reject_directories(tm, tmp_path):
    """register() and is_path_valid() must reject paths that point to directories instead of files."""
    sub_dir = tmp_path / "somedir"
    sub_dir.mkdir()

    # Direct register with a directory as script_name
    assert tm.register("universal_mail_cleaner", str(tmp_path), "somedir") is False

    # If somehow configured with a directory, is_path_valid and launch must reject it
    t = tm.cfg.get_tool("universal_mail_cleaner")
    t.enabled = True
    t.path = str(tmp_path)
    t.main_script = "somedir"
    assert tm.is_path_valid("universal_mail_cleaner") is False
    assert tm.launch("universal_mail_cleaner").startswith("Script not found")


def test_register_from_script_path_handles_directory_or_file(tm, tmp_path):
    """register_from_script_path() discovers the main script if given a tool directory,
    and also accepts direct file paths, while rejecting directories missing main scripts."""
    # 1. Directory with script
    tool_dir = tmp_path / "MyGrabber"
    tool_dir.mkdir()
    script = tool_dir / "UniversalDocsGrabberV1.py"
    script.write_text("# script", encoding="utf-8")

    assert tm.register_from_script_path("universal_docs_grabber", str(tool_dir)) is True
    t = tm.cfg.get_tool("universal_docs_grabber")
    assert t.path == str(tool_dir)
    assert t.main_script == "UniversalDocsGrabberV1.py"
    assert tm.is_path_valid("universal_docs_grabber") is True

    # 2. Direct script file
    assert tm.register_from_script_path("universal_docs_grabber", str(script)) is True
    assert t.path == str(tool_dir)
    assert t.main_script == "UniversalDocsGrabberV1.py"

    # 3. Directory without tool script
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    assert tm.register_from_script_path("universal_docs_grabber", str(empty_dir)) is False


def test_find_script_in_folder_and_scan_ignore_directory_named_like_script(tm, tmp_path, monkeypatch):
    import tool_manager

    tool_dir = tmp_path / "REL-PUB_UniversalMailCleaner"
    (tool_dir / "mail_imap_cleaner_v1.py").mkdir(parents=True)

    assert ToolManager.find_script_in_folder(str(tool_dir), "universal_mail_cleaner") is None

    monkeypatch.setattr(tool_manager, "_SCAN_ROOTS", [tmp_path])
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", tmp_path / "downloads")
    assert tm.scan()["universal_mail_cleaner"] is None


def test_download_tool_rejects_non_http_zipball_url(tm, tmp_path, monkeypatch):
    import io
    import json
    import tool_manager

    download_root = tmp_path / "downloads"
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)
    calls = []

    class FakeResponse:
        def __init__(self, data):
            self.data = io.BytesIO(data)
            self.headers = {}

        def read(self, size=-1):
            return self.data.read(size)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def fake_urlopen(req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else req
        calls.append(url)
        return FakeResponse(
            json.dumps({"tag_name": "v1.0.0", "zipball_url": "ftp://example.com/release.zip"}).encode("utf-8")
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    err = tm.download_tool("universal_mail_cleaner")
    assert err == "Download error: invalid release archive URL"
    assert len(calls) == 1


def test_download_tool_rejects_cleartext_http_zipball_url(tm, tmp_path, monkeypatch):
    import io
    import json
    import tool_manager

    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", tmp_path / "downloads")
    calls = []

    class FakeResponse:
        def __init__(self, data):
            self.data = io.BytesIO(data)
            self.headers = {}

        def read(self, size=-1):
            return self.data.read(size)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def fake_urlopen(req, timeout=None):
        calls.append(req.full_url if hasattr(req, "full_url") else req)
        return FakeResponse(
            json.dumps({"tag_name": "v1.0.0", "zipball_url": "http://example.com/release.zip"}).encode("utf-8")
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    assert tm.download_tool("universal_mail_cleaner") == "Download error: invalid release archive URL"
    assert len(calls) == 1


def test_is_valid_https_url_requires_https_and_host():
    import tool_manager

    assert tool_manager._is_valid_https_url(" https://example.com/release.zip ") is True
    assert tool_manager._is_valid_https_url("http://example.com/release.zip") is False
    assert tool_manager._is_valid_https_url("ftp://example.com/release.zip") is False
    assert tool_manager._is_valid_https_url("https:///release.zip") is False


def test_download_tool_cleans_up_partial_zip_on_stream_failure(tm, tmp_path, monkeypatch):
    import io
    import json
    import tool_manager

    download_root = tmp_path / "downloads"
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)

    class FailingStream:
        headers = {"Content-Length": "100"}

        def read(self, size=-1):
            raise OSError("network drop")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    class FakeMetaResp:
        def __init__(self, data):
            self.data = io.BytesIO(data)

        def read(self, size=-1):
            return self.data.read(size)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def fake_urlopen(req, timeout=None):
        from urllib.parse import urlparse
        url = req.full_url if hasattr(req, "full_url") else req
        if urlparse(url).hostname == "api.github.com":
            return FakeMetaResp(
                json.dumps({"tag_name": "v1.0.0", "zipball_url": "https://example.com/a.zip"}).encode("utf-8")
            )
        return FailingStream()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    err = tm.download_tool("universal_mail_cleaner")
    assert err is not None
    assert "network drop" in err
    assert not (download_root / "universal_mail_cleaner" / "v1.0.0.zip").exists()


def test_download_tool_rejects_symlink_archive_entries(tm, tmp_path, monkeypatch):
    import io
    import json
    import stat
    import zipfile
    import tool_manager

    download_root = tmp_path / "downloads"
    monkeypatch.setattr(tool_manager, "_DOWNLOAD_DIR", download_root)

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w") as zf:
        info = zipfile.ZipInfo("UniversalMailCleaner-1.0.0/link")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(info, "/etc/passwd")
    zip_bytes = zip_buffer.getvalue()

    class FakeResponse:
        def __init__(self, data, headers=None):
            self.data = io.BytesIO(data)
            self.headers = headers or {}

        def read(self, size=-1):
            return self.data.read(size)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def fake_urlopen(req, timeout=None):
        from urllib.parse import urlparse
        url = req.full_url if hasattr(req, "full_url") else req
        if urlparse(url).hostname == "api.github.com":
            return FakeResponse(
                json.dumps({"tag_name": "v1.0.0", "zipball_url": "https://example.com/sym.zip"}).encode("utf-8")
            )
        return FakeResponse(zip_bytes, {"Content-Length": str(len(zip_bytes))})

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    err = tm.download_tool("universal_mail_cleaner")
    assert err is not None
    assert "unsafe archive entry" in err


