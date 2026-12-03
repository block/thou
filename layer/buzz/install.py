#!/usr/bin/env python3
"""Install the built Thou bundle into a private, versioned application directory."""

import argparse
from contextlib import contextmanager
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import unicodedata

PLUGIN_ID = "org.block.thou"
OPERATIONS = ("status", "context", "pending", "decide", "start", "policy")
PLACEHOLDER = "__THOU_COMMAND_PATH__"
MARKER = ".thou-buzz"
MARKER_DATA = b"org.block.thou application layout 1\n"
MAX_ARTIFACT_BYTES = 8 * 1024 * 1024
COMMAND = "runtime/layer/buzz/command.py"
SOURCE_LIMITS = {
    "VERSION": 32,
    "manifest.template.json": 16 * 1024,
    "install.py": 1024 * 1024,
    "plugin.js": MAX_ARTIFACT_BYTES,
    "README.md": 256 * 1024,
    "LICENSE": 256 * 1024,
    **{name: 1024 * 1024 for name in (
        COMMAND, "runtime/layer/buzz/native.py",
        "runtime/layer/thou_host/__init__.py", "runtime/layer/thou_host/forgotten.py",
        "runtime/layer/thou_host/formats.py", "runtime/layer/thou_host/host.py",
        "runtime/layer/thou_host/said.py", "runtime/layer/thou_host/storefs.py",
    )},
}


class InstallError(Exception):
    pass


def _controls(text):
    return any(unicodedata.category(char) in {"Cc", "Cf", "Cs"} for char in text)


def _absolute(value):
    value = os.fspath(value)
    if (not value.startswith("/") or value.startswith("//")
            or ".." in value.split("/") or _controls(value)):
        raise InstallError("Use an absolute local path without traversal or control characters.")
    return Path(value)


def _directory(path, mode=None):
    info = path.lstat()  # Never follow a symlink.
    permissions = stat.S_IMODE(info.st_mode)
    if not stat.S_ISDIR(info.st_mode):
        raise InstallError(f"Not a directory (symlinks are refused): {path}")
    if mode is None:
        # Allow trusted sticky ancestors such as /private/tmp. Do not write to
        # a shared ancestor; the application parent below has to be user-owned.
        if info.st_uid not in (0, os.geteuid()) or (permissions & 0o022 and not permissions & stat.S_ISVTX):
            raise InstallError(f"Unsafe directory owner or permissions: {path}")
    elif info.st_uid != os.geteuid() or permissions != mode:
        raise InstallError(f"Unexpected owner or permissions: {path}")
    return info


def _not_store(path):
    # Check names only. Do not open personal files or use them as app state.
    if any(os.path.lexists(path / name) for name in ("me.md", "watches.md", "journal.md", "policy.json")):
        raise InstallError(f"Choose an application directory outside the context store: {path}")


def _directories(path, *, create=False):
    for directory in (*reversed(path.parents), path):
        try:
            info = _directory(directory)
        except FileNotFoundError:
            if not create:
                raise
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o022:
                raise InstallError(f"Application directories need a private, user-owned parent: {directory.parent}")
            try:
                directory.mkdir(mode=0o700)
                directory.chmod(0o700)
            except FileExistsError:
                pass
            info = _directory(directory)
        if create:
            _not_store(directory)
    if create and (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o022):
        raise InstallError(f"Application directories need a private, user-owned parent: {path}")


def _file_info(info, path, limit, mode):
    permissions = stat.S_IMODE(info.st_mode)
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit
            or info.st_uid not in (0, os.geteuid()) or not permissions & 0o400 or permissions & 0o7022):
        raise InstallError(f"Not a bounded, safe regular file: {path}")
    if mode is not None and (info.st_uid != os.geteuid() or permissions != mode):
        raise InstallError(f"Unexpected owner or permissions: {path}")


@contextmanager
def _file(path, limit, mode=None):
    before = path.lstat()
    _file_info(before, path, limit, mode)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        opened = os.fstat(stream.fileno())
        _file_info(opened, path, limit, mode)
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise InstallError(f"File changed while opening it: {path}")
        yield stream
        if os.fstat(stream.fileno()).st_ctime_ns != opened.st_ctime_ns:
            raise InstallError(f"File changed while reading it: {path}")


def _read(path, limit, mode=None):
    with _file(path, limit, mode) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise InstallError(f"File exceeds its size limit: {path}")
    return data


def _payload(bundle_dir):
    _directories(bundle_dir)
    payload = {}
    for name, limit in SOURCE_LIMITS.items():
        target = bundle_dir / name
        for parent in reversed(target.relative_to(bundle_dir).parents):
            _directory(bundle_dir / parent)
        payload[name] = _read(target, limit)
    return payload


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise InstallError("Manifest has duplicate fields.")
    return obj


def _commands(path):
    return [{"id": f"thou-{op}", "program": "python3", "args": ["-I", path, op],
             "maxInputBytes": 65536, "maxOutputBytes": 1048576} for op in OPERATIONS]


def _manifest(payload, command_path):
    manifest = json.loads(payload["manifest.template.json"].decode("utf-8"), object_pairs_hook=_unique)
    if (not isinstance(manifest, dict) or set(manifest) != {"id", "name", "apiVersion", "description", "host"}
            or manifest["id"] != PLUGIN_ID or manifest["name"] != "Thou"
            or type(manifest["apiVersion"]) is not int or manifest["apiVersion"] != 1
            or not isinstance(manifest["description"], str) or not manifest["description"].strip()
            or _controls(manifest["description"]) or len(manifest["description"].encode("utf-8")) > 280
            or manifest["host"] != {"commands": _commands(PLACEHOLDER)}):
        raise InstallError("Invalid Thou API v1 manifest template or host access.")
    command_path = str(command_path)
    if len(command_path.encode("utf-8")) > 1024:
        raise InstallError("The installed command path would exceed Buzz's 1024-byte argument limit.")
    manifest["host"] = {"commands": _commands(command_path)}
    code = payload["plugin.js"].decode("utf-8")
    readme = payload["README.md"].decode("utf-8")
    if not code.strip() or "\0" in code:
        raise InstallError("Empty or invalid plugin module.")
    # Buzz limits the serialized artifact, not just the raw JavaScript file.
    artifact = json.dumps({"manifest": manifest, "code": code, "readme": readme},
                          ensure_ascii=True, separators=(",", ":")).encode("ascii")
    if len(artifact) + 1024 > MAX_ARTIFACT_BYTES:
        raise InstallError("The Buzz artifact would exceed 8 MiB after serialization.")
    return (json.dumps(manifest, ensure_ascii=True, indent=2) + "\n").encode("ascii")


def _version(payload):
    if not re.fullmatch(rb"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}\n", payload["VERSION"]):
        raise InstallError("Invalid package version.")
    sha = hashlib.sha256()
    for name, data in sorted(payload.items()):
        sha.update(name.encode("ascii") + b"\0" + len(data).to_bytes(8, "big") + data)
    return payload["VERSION"].decode("ascii").strip() + "-" + sha.hexdigest()


def _write(path, data, mode):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fchmod(stream.fileno(), mode)
        os.fsync(stream.fileno())


@contextmanager
def _application(app_dir):
    _directory(app_dir, mode=0o700)
    _not_store(app_dir)
    try:
        marker = _file(app_dir / MARKER, len(MARKER_DATA), 0o600)
        with marker as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            if stream.read(len(MARKER_DATA) + 1) != MARKER_DATA:
                raise InstallError(f"Not a managed Thou Buzz application directory: {app_dir}")
            yield
    except FileNotFoundError as error:
        if error.filename == str(app_dir / MARKER):
            raise InstallError(f"Not a managed Thou Buzz application directory: {app_dir}") from error
        raise


def _check_installed(version_dir, files, directories):
    for rel in directories:
        path = version_dir / rel
        _directory(path, mode=0o500)
        expected = {p.name for p in (*files, *directories) if p != rel and p.parent == rel}
        if set(os.listdir(path)) != expected:
            raise InstallError(f"Existing install does not have the expected files: {path}")
    for rel, data in files.items():
        if _read(version_dir / rel, len(data), 0o400) != data:
            raise InstallError(f"Existing install does not match the bundle: {version_dir / rel}")


def _rename_new(source, target):
    # Plain POSIX rename can replace an unrelated empty directory if it
    # appears during staging. Use the OS's atomic no-replace operations.
    libc = ctypes.CDLL(None, use_errno=True)
    old, new = os.fsencode(source), os.fsencode(target)
    try:
        if sys.platform == "darwin":
            rename = libc.renamex_np
            rename.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint)
            result = rename(old, new, 4)  # RENAME_EXCL
        elif sys.platform == "linux":
            rename = libc.renameat2
            rename.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
            result = rename(-100, old, -100, new, 1)  # AT_FDCWD, RENAME_NOREPLACE
        else:
            raise InstallError("This installer supports macOS and Linux.")
    except AttributeError as error:
        raise InstallError("This system lacks atomic rename without replacement.") from error
    if result != 0:
        number = ctypes.get_errno()
        raise OSError(number, os.strerror(number), str(target))


@contextmanager
def _stage(parent):
    stage = Path(tempfile.mkdtemp(dir=parent, prefix=".thou-install-"))
    try:
        stage.chmod(0o700)
        yield stage
    finally:
        if stage.exists():
            for path, _, _ in os.walk(stage):
                os.chmod(path, 0o700)
            shutil.rmtree(stage)


def _publish(version_dir, files, directories):
    with _stage(version_dir.parent) as stage:
        for path in directories[1:]:
            (stage / path).mkdir(mode=0o700)
            (stage / path).chmod(0o700)
        for path, data in files.items():
            _write(stage / path, data, 0o400)
        for path in reversed(directories):
            (stage / path).chmod(0o500)
        _rename_new(stage, version_dir)


def _initialize(app_dir, version, files, directories):
    with _stage(app_dir.parent) as stage:
        _write(stage / MARKER, MARKER_DATA, 0o600)
        _publish(stage / version, files, directories)
        try:
            _rename_new(stage, app_dir)
        except FileExistsError:
            return False  # Another installer or an unrelated directory won the name.
    return True


def install(bundle_dir, app_dir):
    bundle_dir, app_dir = _absolute(bundle_dir), _absolute(app_dir)
    if app_dir == Path("/") or any(part.casefold() == ".me" for part in app_dir.parts):
        raise InstallError("Choose a separate application directory, never .me or a person store.")
    payload = _payload(bundle_dir)
    version_dir = app_dir / _version(payload)
    files = {
        Path("buzz/manifest.json"): _manifest(payload, version_dir / COMMAND),
        Path("buzz/plugin.js"): payload["plugin.js"],
        Path("buzz/README.md"): payload["README.md"],
        Path("LICENSE"): payload["LICENSE"],
        **{Path(name): data for name, data in payload.items() if name.startswith("runtime/")},
    }
    directories = sorted({parent for path in files for parent in path.parents}, key=lambda p: (len(p.parts), str(p)))
    _directories(app_dir.parent, create=True)
    if not os.path.lexists(app_dir) and _initialize(app_dir, version_dir.name, files, directories):
        return version_dir / "buzz"
    with _application(app_dir):
        if os.path.lexists(version_dir):
            _check_installed(version_dir, files, directories)
        else:
            _publish(version_dir, files, directories)
    return version_dir / "buzz"


def _default_app_dir():
    home = Path.home()
    return home / ("Library/Application Support" if sys.platform == "darwin" else ".local/share") / PLUGIN_ID


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-dir", metavar="ABSOLUTE_DIRECTORY", default=None,
                        help="private application directory (default: per-user application support)")
    args = parser.parse_args()
    try:
        if sys.version_info < (3, 9):
            raise InstallError("Thou Buzz requires Python 3.9 or newer.")
        bundle_dir = Path(__file__).absolute().parent
        print(install(bundle_dir, args.app_dir if args.app_dir is not None else _default_app_dir()))
    except (InstallError, OSError, ValueError, RecursionError, RuntimeError) as error:
        print(f"Thou Buzz install: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
