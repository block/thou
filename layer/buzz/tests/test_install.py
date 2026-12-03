import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HOST = Path(__file__).resolve().parents[1]
REPO = HOST.parents[1]
OPERATIONS = ("status", "context", "pending", "decide", "start", "policy")
RUNTIME = ("layer/buzz/command.py", "layer/buzz/native.py", "layer/thou_host/__init__.py",
           "layer/thou_host/forgotten.py", "layer/thou_host/formats.py", "layer/thou_host/host.py",
           "layer/thou_host/said.py", "layer/thou_host/storefs.py")
PLUGIN = b"export const inject = []; export function apply(ctx) {}\n"


def load_installer():
    spec = importlib.util.spec_from_file_location("thou_install_test", HOST / "install.py")
    installer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(installer)
    return installer


class Installation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="thou-buzz-install-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.distribution = self.root / "relocated dist"
        self.distribution.mkdir()
        self.app = self.root / "Application Support" / "Thou ápp"
        self.home = self.root / "temporary home"
        self.home.mkdir()
        self.me = self.home / ".me"
        self.me.mkdir()
        (self.me / "me.md").write_text("INTERNAL CANARY\n", encoding="utf-8")
        self.cwd = self.root / "untrusted working directory"
        self.cwd.mkdir()
        (self.cwd / "json.py").write_text('raise RuntimeError("imported cwd")\n', encoding="utf-8")
        (self.cwd / "native.py").write_text('raise RuntimeError("imported cwd")\n', encoding="utf-8")
        self.env = {**os.environ, "HOME": str(self.home), "ME_HOME": str(self.me), "PYTHONPATH": str(self.cwd)}
        for source, target in [(HOST / "install.py", "install.py"), (HOST / "README.md", "README.md"),
                               (HOST / "manifest.json", "manifest.template.json"), (REPO / "LICENSE", "LICENSE"),
                               *((REPO / name, "runtime/" + name) for name in RUNTIME)]:
            copied = self.distribution / target
            copied.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, copied)
        (self.distribution / "VERSION").write_bytes(b"0.1.0\n")
        (self.distribution / "plugin.js").write_bytes(PLUGIN)

    def install(self, *args):
        return subprocess.run([sys.executable, "-I", str(self.distribution / "install.py"), *map(str, args)],
                              cwd=self.cwd, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              encoding="utf-8", timeout=5)

    def installed(self, app=None):
        result = self.install("--app-dir", self.app if app is None else app)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        folder = Path(result.stdout.strip())
        self.assertEqual(folder.name, "buzz")
        return folder

    def run_command(self, command, obj=None, *, raw=None):
        return subprocess.run([command["program"], *command["args"]], cwd=self.cwd, env=self.env,
                              input=json.dumps(obj).encode() if raw is None else raw,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)

    def test_installs_minimal_readonly_version_and_runs_without_distribution(self):
        (self.distribution / "private-extra").symlink_to(self.me, target_is_directory=True)
        folder = self.installed()
        version = folder.parent
        self.assertRegex(version.name, r"^0\.1\.0-[a-f0-9]{64}$")
        self.assertEqual(version.parent, self.app)
        self.assertEqual({p.name for p in folder.iterdir()}, {"manifest.json", "plugin.js", "README.md"})
        self.assertEqual((folder / "plugin.js").read_bytes(), PLUGIN)
        self.assertEqual({p.name for p in version.iterdir()}, {"buzz", "runtime", "LICENSE"})
        self.assertEqual({str(p.relative_to(version / "runtime")) for p in (version / "runtime").rglob("*") if p.is_file()},
                         set(RUNTIME))
        self.assertEqual(stat.S_IMODE(self.app.stat().st_mode), 0o700)
        for item in [version, *version.rglob("*")]:
            self.assertEqual(stat.S_IMODE(item.stat().st_mode), 0o500 if item.is_dir() else 0o400, item)

        manifest = json.loads((folder / "manifest.json").read_bytes())
        self.assertEqual((manifest["id"], manifest["name"], manifest["apiVersion"]), ("org.block.thou", "Thou", 1))
        command_path = str(version / "runtime/layer/buzz/command.py")
        commands = manifest["host"]["commands"]
        self.assertEqual(manifest["host"], {"commands": [
            {"id": "thou-" + op, "program": "python3", "args": ["-I", command_path, op],
             "maxInputBytes": 65536, "maxOutputBytes": 1048576} for op in OPERATIONS]})
        self.assertNotIn(str(REPO), (folder / "manifest.json").read_text(encoding="utf-8"))
        self.distribution.rename(self.root / "moved after install")
        public_store = self.root / "explicit public store"
        raw = self.run_command(commands[0], {"root": str(public_store)})
        self.assertEqual(raw.returncode, 0, raw.stderr)
        self.assertEqual(json.loads(raw.stdout)["data"]["memory"], "absent")
        self.assertFalse(public_store.exists())
        self.assertEqual(list(version.rglob("__pycache__")), [])

    def test_idempotent_install_and_new_build_keep_existing_version(self):
        first = self.installed()
        manifest = first / "manifest.json"
        original = manifest.stat()
        unrelated = self.app / "keep.txt"
        unrelated.write_bytes(b"personal contents")
        self.assertEqual(first, self.installed())
        self.assertEqual((manifest.stat().st_ino, manifest.stat().st_mtime_ns),
                         (original.st_ino, original.st_mtime_ns))
        (self.distribution / "plugin.js").write_bytes(PLUGIN + b"// new version\n")
        second = self.installed()
        self.assertNotEqual(first, second)
        self.assertEqual((first / "plugin.js").read_bytes(), PLUGIN)
        self.assertEqual(unrelated.read_bytes(), b"personal contents")

    def test_default_app_dir_does_not_use_or_modify_me(self):
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = self.home / ("Library/Application Support" if sys.platform == "darwin" else ".local/share") / "org.block.thou"
        self.assertEqual(Path(result.stdout.strip()).parents[1], expected)
        self.assertEqual(list(self.me.iterdir()), [self.me / "me.md"])
        self.assertEqual((self.me / "me.md").read_bytes(), b"INTERNAL CANARY\n")

    def test_refuses_unmanaged_destination_me_and_identifiable_store_ancestor(self):
        self.app.mkdir(mode=0o700, parents=True)
        personal = self.app / "keep.txt"
        personal.write_bytes(b"keep")
        result = self.install("--app-dir", self.app)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(list(self.app.iterdir()), [personal])
        self.assertEqual(personal.read_bytes(), b"keep")
        for store_dir in (self.root / ".me", self.me / "nested app"):
            self.assertEqual(self.install("--app-dir", store_dir).returncode, 1)
            self.assertFalse(store_dir.exists())
        separate_store = self.root / "existing store"
        separate_store.mkdir()
        (separate_store / "me.md").write_bytes(b"not an app")
        new_app = separate_store / "nested" / "app"
        self.assertEqual(self.install("--app-dir", new_app).returncode, 1)
        self.assertFalse(new_app.parent.exists())

    def test_refuses_symlink_directories_and_unsafe_source_files(self):
        real_parent = self.root / "target"
        real_parent.mkdir()
        alias = self.root / "alias"
        alias.symlink_to(real_parent, target_is_directory=True)
        for target in (alias, alias / "new"):
            self.assertEqual(self.install("--app-dir", target).returncode, 1)
        self.assertEqual(list(real_parent.iterdir()), [])
        copied = self.distribution / "runtime/layer/thou_host/host.py"
        contents = copied.read_bytes()
        copied.unlink()
        copied.symlink_to(REPO / "layer/thou_host/host.py")
        self.assertEqual(self.install("--app-dir", self.app).returncode, 1)
        copied.unlink()
        copied.write_bytes(contents)
        copied.chmod(0o666)
        self.assertEqual(self.install("--app-dir", self.app).returncode, 1)
        self.assertFalse(self.app.exists())

    def test_refuses_tampered_existing_version(self):
        folder = self.installed()
        plugin = folder / "plugin.js"
        plugin.chmod(0o600)
        plugin.write_bytes(PLUGIN.replace(b"ctx", b"bad"))
        plugin.chmod(0o400)
        self.assertEqual(self.install("--app-dir", self.app).returncode, 1)
        self.assertIn(b"bad", plugin.read_bytes())

    def test_checks_argument_bytes_artifact_size_and_manifest_grants_before_writing(self):
        long_path = self.root.joinpath(*(["é" * 100] * 5), "app")
        result = self.install("--app-dir", long_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("1024-byte", result.stderr)
        for path in ("relative", f"{self.root}/alleged/../app", f"{self.root}/space\napp"):
            self.assertEqual(self.install("--app-dir", path).returncode, 1)
        self.assertFalse((self.root / ("é" * 100)).exists())
        manifest = self.distribution / "manifest.template.json"
        original = manifest.read_bytes()
        manifest.write_bytes(original.replace(b'"commands":', b'"mcp":true,"commands":'))
        self.assertEqual(self.install("--app-dir", self.app).returncode, 1)
        manifest.write_bytes(original)
        (self.distribution / "plugin.js").write_bytes(b"export const content = '" + b"\x01" * (2 * 1024 * 1024) + b"';")
        result = self.install("--app-dir", self.app)
        self.assertEqual(result.returncode, 1)
        self.assertIn("after serialization", result.stderr)
        self.assertFalse(self.app.parent.exists())

    def test_staging_failure_leaves_no_partial_version_and_is_retryable(self):
        installer = load_installer()
        write = installer._write

        def fail_on_plugin(path, data, mode):
            if path.name == "plugin.js":
                raise OSError("simulated staging failure")
            write(path, data, mode)

        with mock.patch.object(installer, "_write", fail_on_plugin):
            with self.assertRaisesRegex(OSError, "simulated staging failure"):
                installer.install(self.distribution, self.app)
        self.assertFalse(self.app.exists())
        self.assertEqual(list(self.app.parent.iterdir()), [])
        self.assertTrue(self.installed().is_dir())

    def test_unrelated_empty_directory_appearing_at_publish_is_not_replaced(self):
        installer = load_installer()
        rename_new = installer._rename_new
        inode = []

        def create_destination_first(source, target):
            if target == self.app:
                target.mkdir(mode=0o700)
                inode.append(target.stat().st_ino)
            rename_new(source, target)

        with mock.patch.object(installer, "_rename_new", create_destination_first):
            with self.assertRaisesRegex(installer.InstallError, "Not a managed"):
                installer.install(self.distribution, self.app)
        self.assertEqual(inode, [self.app.stat().st_ino])
        self.assertEqual(list(self.app.iterdir()), [])
        self.assertEqual(list(self.app.parent.iterdir()), [self.app])

    def test_buzz_wrapper_preserves_error_envelopes_and_native_cli_status(self):
        folder = self.installed()
        manifest = json.loads((folder / "manifest.json").read_bytes())
        commands = {c["id"]: c for c in manifest["host"]["commands"]}
        public_store = self.root / "explicit public store"

        def execute(op, fields=None, raw=None):
            result = self.run_command(commands["thou-" + op], {"root": str(public_store), **(fields or {})}, raw=raw)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        self.assertEqual(execute("decide")["error"]["code"], "approval_required")
        malformed = execute("status", raw=b"invalid json")
        self.assertEqual(malformed["error"]["code"], "bad_json")
        self.assertEqual(execute("status", raw=b" " * 65537)["error"]["code"], "input_too_large")
        direct = {"program": "python3", "args": ["-I", str(folder.parent / "runtime/layer/buzz/native.py"), "status"]}
        result = self.run_command(direct, raw=b"invalid json")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout), malformed)
        self.assertTrue(execute("start", {"approved": True, "text": "My temporary store."})["ok"])
        self.assertIn("My temporary store.", execute("context")["data"]["entries"][0]["text"])
        self.assertEqual(execute("pending")["data"]["proposals"], [])
        self.assertTrue(execute("policy", {"approved": True, "state": "off"})["ok"])
        self.assertEqual(execute("context")["data"]["entries"], [])
        self.assertEqual((self.me / "me.md").read_bytes(), b"INTERNAL CANARY\n")

    def test_wrapper_does_not_hide_unexpected_status_or_output(self):
        path = self.root / "command fixture"
        path.mkdir()
        shutil.copyfile(HOST / "command.py", path / "command.py")
        command = {"program": "python3", "args": ["-I", str(path / "command.py"), "status"]}
        for native_code in (
            'stdout.write(\'{"ok":false,"error":{"code":"internal_error","message":"bad"}}\'); return 1',
            'stdout.write(\'{"ok":false,"error":{"code":"bad_json","message":"bad"}}\'); return 2',
            'stdout.write(\'{"ok":false,"ok":false,"error":{"code":"bad_json","message":"bad"}}\'); return 1',
            'stdout.write("not JSON"); return 1',
            'print("extra output"); return 0',
            'stdout.write(\'{"ok":true,"data":{"text":"\' + "x" * (1024*1024) + \'"}}\'); return 0',
            'raise RuntimeError("unexpected failure")',
        ):
            with self.subTest(native_code=native_code):
                (path / "native.py").write_text(f"def main(stdout):\n    {native_code}\n", encoding="utf-8")
                result = self.run_command(command, {})
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")


if __name__ == "__main__":
    unittest.main()
