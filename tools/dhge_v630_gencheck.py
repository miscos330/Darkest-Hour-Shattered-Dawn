"""--check mode for the content generators: run a generator with every file write captured in memory,
then compare the captured outputs with the files on disk. Nothing is written.

    from dhge_v630_gencheck import run_check
    raise SystemExit(run_check("build_v540_content", main, ROOT))

While the generator runs, ``Path.write_text/write_bytes/open/unlink/mkdir/touch/rename/replace``,
``os.mkdir/makedirs`` and the builtin ``open`` / ``io.open`` go to an in-memory overlay; reads of a path the
generator already wrote return the overlay content, so read-modify-write generators see their own
output, and ``Path.exists/is_file/is_dir`` and ``os.path.exists/isfile/isdir`` see overlay files and
directories. ``mkdir`` raises FileExistsError / FileNotFoundError like the real call. Calls that could
change the disk behind the overlay's back (os.open/fdopen/remove/rename/replace/symlink/link/truncate/
chmod/utime, Path.copy/copy_into/symlink_to/hardlink_to/rmdir/chmod/lchmod, shutil copy/move/rmtree,
subprocess, os.system/popen/spawn*/posix_spawn*/exec*/startfile, and io.FileIO / _io.FileIO / _io.open on a
path in a writing mode) raise CheckRefused instead. CheckRefused derives from BaseException, so a generator's
``except Exception`` cannot swallow it, and every refusal is also recorded on the overlay: a refusal caught by
a bare ``except`` still fails the check.
io.FileIO and _io.open still accept an int file descriptor (os.open is refused, so such a descriptor
did not come from the generator's own path writes; importlib writes .pyc files this way) and plain
reads of disk files; a FileIO read of a path the overlay holds is refused, _io.open reads go through the
overlay. Directory listings (glob/iterdir/os.walk) still show the disk, not the overlay.

Exit codes: 0 every output reproduces byte-for-byte; 1 at least one output differs (summary printed);
2 the generator could not run (missing inputs, crash, refused call).
"""

from __future__ import annotations

import _io
import builtins
import difflib
import hashlib
import io
import os
import shutil
import stat as stat_mod
import subprocess
import sys
import traceback
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DIFF_LINES = 16
StrPath = str | os.PathLike[str]
_MISSING = object()


class CheckRefused(BaseException):
    """The generator called something the dry-run overlay cannot contain."""


def _key(p: StrPath) -> str:
    return os.path.normcase(os.path.abspath(os.fspath(p)))


def _encode(data: str, encoding: str | None, errors: str | None, newline: str | None) -> bytes:
    buf = io.BytesIO()
    w = io.TextIOWrapper(buf, encoding=io.text_encoding(encoding), errors=errors, newline=newline, write_through=True)
    w.write(data)
    w.flush()
    out = buf.getvalue()
    w.detach()
    return out


def _decode(data: bytes, encoding: str | None, errors: str | None, newline: str | None) -> str:
    r = io.TextIOWrapper(io.BytesIO(data), encoding=io.text_encoding(encoding), errors=errors, newline=newline)
    try:
        return r.read()
    finally:
        r.detach()


class _CaptureBuffer(io.BytesIO):
    def __init__(self, sink: Callable[[bytes], None], initial: bytes = b"") -> None:
        super().__init__(initial)
        self._sink = sink

    def close(self) -> None:
        if not self.closed:
            self._sink(self.getvalue())
        super().close()


class Overlay:
    """In-memory file layer. ``files`` maps a normalised absolute path to bytes, or None for a deletion."""

    def __init__(self) -> None:
        self.files: dict[str, bytes | None] = {}
        self.display: dict[str, Path] = {}
        self.dirs: set[str] = set()
        self.refusals: list[str] = []

    def put(self, p: StrPath, data: bytes) -> None:
        k = _key(p)
        self.files[k] = data
        self.display.setdefault(k, Path(os.path.abspath(os.fspath(p))))
        self._add_dirs(os.path.dirname(k))

    def add_dir(self, p: StrPath) -> None:
        """Record a directory and every ancestor of it."""
        self._add_dirs(_key(p))

    def _add_dirs(self, d: str) -> None:
        while d and d not in self.dirs:
            self.dirs.add(d)
            nxt = os.path.dirname(d)
            if nxt == d:
                break
            d = nxt

    def delete(self, p: StrPath) -> None:
        k = _key(p)
        self.files[k] = None
        self.display.setdefault(k, Path(os.path.abspath(os.fspath(p))))

    def lookup(self, p: StrPath) -> tuple[bool, bytes | None]:
        k = _key(p)
        if k in self.files:
            return True, self.files[k]
        return False, None


@dataclass
class Mismatch:
    path: Path
    status: str  # "differs" | "missing on disk" | "would delete"
    detail: str


@contextmanager
def capture_writes(overlay: Overlay):
    """Patch the filesystem write paths onto ``overlay`` for the duration of the block."""
    P = Path
    orig = {
        "read_text": P.read_text,
        "read_bytes": P.read_bytes,
        "exists": P.exists,
        "is_file": P.is_file,
        "is_dir": P.is_dir,
        "stat": P.stat,
    }
    orig_open = builtins.open
    orig_io_open = io.open
    orig_raw_io_open = _io.open
    orig_fileio = io.FileIO
    orig_raw_fileio = _io.FileIO
    orig_path_exists = os.path.exists
    orig_path_isfile = os.path.isfile
    orig_path_isdir = os.path.isdir
    # Path methods the overlay replaces or refuses; Path.copy/copy_into only exist from Python 3.14.
    path_names = (
        "write_text", "write_bytes", "read_text", "read_bytes", "open", "exists", "is_file", "is_dir", "stat",
        "unlink", "mkdir", "touch", "rename", "replace", "rmdir", "copy", "copy_into", "symlink_to", "hardlink_to",
        "chmod", "lchmod",
    )
    saved_path = {name: P.__dict__.get(name, _MISSING) for name in path_names if hasattr(P, name)}
    refused = {
        (os, "open"): os.open,
        (os, "fdopen"): os.fdopen,
        (os, "remove"): os.remove,
        (os, "unlink"): os.unlink,
        (os, "rename"): os.rename,
        (os, "replace"): os.replace,
        (os, "rmdir"): os.rmdir,
        (os, "removedirs"): os.removedirs,
        (os, "symlink"): os.symlink,
        (os, "link"): os.link,
        (os, "truncate"): os.truncate,
        (os, "chmod"): os.chmod,
        (os, "utime"): os.utime,
        (shutil, "copyfile"): shutil.copyfile,
        (shutil, "copy"): shutil.copy,
        (shutil, "copy2"): shutil.copy2,
        (shutil, "copytree"): shutil.copytree,
        (shutil, "move"): shutil.move,
        (shutil, "rmtree"): shutil.rmtree,
        (subprocess, "run"): subprocess.run,
        (subprocess, "Popen"): subprocess.Popen,
        (subprocess, "call"): subprocess.call,
        (subprocess, "check_call"): subprocess.check_call,
        (subprocess, "check_output"): subprocess.check_output,
    }
    # Process launchers: a child process writes outside the overlay. Which ones exist depends on the platform.
    for name in ("system", "popen", "startfile", "posix_spawn", "posix_spawnp",
                 "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
                 "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe"):
        if hasattr(os, name):
            refused[(os, name)] = getattr(os, name)
    orig_makedirs = os.makedirs
    orig_mkdir = os.mkdir

    def deny(msg: str) -> CheckRefused:
        overlay.refusals.append(msg)
        return CheckRefused(msg)

    def _virtual_open(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None):
        if isinstance(file, int):
            return orig_open(file, mode, buffering, encoding, errors, newline, closefd, opener)
        known, content = overlay.lookup(file)
        writing = any(c in mode for c in "wax+")
        if writing:
            if "x" in mode and ((known and content is not None) or (not known and orig_path_exists(file))):
                raise FileExistsError(f"[check] {file}")
            initial = b""
            if "w" not in mode:
                if known:
                    initial = content or b""
                elif orig_path_isfile(file):
                    with orig_open(file, "rb") as fh:
                        initial = fh.read()
            raw = _CaptureBuffer(lambda data, f=file: overlay.put(f, data), initial)
            if "a" in mode:
                raw.seek(0, io.SEEK_END)
        else:
            if not known:
                return orig_open(file, mode, buffering, encoding, errors, newline, closefd, opener)
            if content is None:
                raise FileNotFoundError(f"[check] deleted earlier in this run: {file}")
            raw = io.BytesIO(content)
        if "b" in mode:
            return raw
        return io.TextIOWrapper(raw, encoding=io.text_encoding(encoding), errors=errors, newline=newline)

    def _writes(mode: str) -> bool:
        return any(c in mode for c in "wax+")

    def raw_io_open(file, mode="r", *args, **kwargs):
        if isinstance(file, int):
            return orig_raw_io_open(file, mode, *args, **kwargs)
        if _writes(mode):
            raise deny(f"--check cannot contain _io.open() in mode {mode!r}; the generator must use open/Path.write_*")
        return _virtual_open(file, mode, *args, **kwargs)

    class GuardedFileIO(orig_fileio):  # type: ignore[misc, valid-type]
        def __init__(self, file, mode="r", closefd=True, opener=None):
            if not isinstance(file, int):
                if _writes(mode):
                    raise deny(f"--check cannot contain io.FileIO() in mode {mode!r}; the generator must use open/Path.write_*")
                if overlay.lookup(os.fsdecode(file))[0]:
                    raise deny(f"--check cannot contain io.FileIO() on a path this run wrote or deleted: {file}")
            super().__init__(file, mode, closefd, opener)

    def write_text(self, data, encoding=None, errors=None, newline=None):
        if not isinstance(data, str):
            raise TypeError(f"data must be str, not {type(data).__name__}")
        overlay.put(self, _encode(data, encoding, errors, newline))
        return len(data)

    def write_bytes(self, data):
        b = bytes(memoryview(data))
        overlay.put(self, b)
        return len(b)

    def read_bytes(self):
        known, content = overlay.lookup(self)
        if not known:
            return orig["read_bytes"](self)
        if content is None:
            raise FileNotFoundError(f"[check] deleted earlier in this run: {self}")
        return content

    def read_text(self, encoding=None, errors=None, newline=None):
        known, content = overlay.lookup(self)
        if not known:
            if newline is None:
                return orig["read_text"](self, encoding, errors)
            return orig["read_text"](self, encoding, errors, newline)
        if content is None:
            raise FileNotFoundError(f"[check] deleted earlier in this run: {self}")
        return _decode(content, encoding, errors, newline)

    def path_open(self, mode="r", buffering=-1, encoding=None, errors=None, newline=None):
        return _virtual_open(self, mode, buffering, encoding, errors, newline)

    def exists(self, *a, **kw):
        known, content = overlay.lookup(self)
        if known:
            return content is not None
        return _key(self) in overlay.dirs or orig["exists"](self, *a, **kw)

    def is_file(self, *a, **kw):
        known, content = overlay.lookup(self)
        if known:
            return content is not None
        return orig["is_file"](self, *a, **kw)

    def is_dir(self, *a, **kw):
        known, content = overlay.lookup(self)
        if known and content is not None:
            return False
        return _key(self) in overlay.dirs or orig["is_dir"](self, *a, **kw)

    def stat(self, *a, **kw):
        known, content = overlay.lookup(self)
        if not known:
            return orig["stat"](self, *a, **kw)
        if content is None:
            raise FileNotFoundError(f"[check] deleted earlier in this run: {self}")
        return os.stat_result((stat_mod.S_IFREG | 0o644, 0, 0, 1, 0, 0, len(content), 0, 0, 0))

    def unlink(self, missing_ok=False):
        if not exists(self):
            if missing_ok:
                return
            raise FileNotFoundError(f"[check] {self}")
        overlay.delete(self)

    def path_exists(p: Any) -> bool:
        if isinstance(p, int):
            return orig_path_exists(p)
        known, content = overlay.lookup(p)
        if known:
            return content is not None or _key(p) in overlay.dirs
        return _key(p) in overlay.dirs or orig_path_exists(p)

    def path_isfile(p: Any) -> bool:
        if isinstance(p, int):
            return orig_path_isfile(p)
        known, content = overlay.lookup(p)
        if known:
            return content is not None
        return orig_path_isfile(p)

    def path_isdir(p: Any) -> bool:
        if isinstance(p, int):
            return orig_path_isdir(p)
        known, content = overlay.lookup(p)
        if known and content is not None:
            return False
        return _key(p) in overlay.dirs or orig_path_isdir(p)

    def make_dir(p: StrPath, parents: bool, exist_ok: bool) -> None:
        """Path.mkdir / os.mkdir / os.makedirs semantics, recorded in the overlay."""
        if path_exists(p):
            if exist_ok and path_isdir(p):
                return
            raise FileExistsError(f"[check] {p}")
        parent = os.path.dirname(os.path.abspath(os.fspath(p)))
        if not path_isdir(parent):
            if not parents:
                raise FileNotFoundError(f"[check] parent directory missing: {p}")
            make_dir(parent, True, True)
        overlay.add_dir(p)

    def mkdir(self, mode=0o777, parents=False, exist_ok=False):
        make_dir(self, parents, exist_ok)

    def touch(self, mode=0o666, exist_ok=True):
        if not exists(self):
            overlay.put(self, b"")

    def rename(self, target):
        data = read_bytes(self)
        overlay.put(target, data)
        overlay.delete(self)
        return Path(target)

    def refuse(name: str):
        def _r(*_a, **_kw):
            raise deny(f"--check cannot contain {name}(); the generator must use Path.write_*/unlink")

        return _r

    def makedirs(name, mode=0o777, exist_ok=False):
        make_dir(name, True, exist_ok)

    def os_mkdir(path, mode=0o777, *, dir_fd=None):
        if dir_fd is not None:
            raise deny("--check cannot contain os.mkdir(dir_fd=...)")
        make_dir(path, False, False)

    path_patches: dict[str, Callable[..., Any]] = {
        "write_text": write_text,
        "write_bytes": write_bytes,
        "read_text": read_text,
        "read_bytes": read_bytes,
        "open": path_open,
        "exists": exists,
        "is_file": is_file,
        "is_dir": is_dir,
        "stat": stat,
        "unlink": unlink,
        "mkdir": mkdir,
        "touch": touch,
        "rename": rename,
        "replace": rename,
    }
    for name in saved_path:
        if name not in path_patches:
            path_patches[name] = refuse(f"Path.{name}")
    try:
        for name, fn in path_patches.items():
            setattr(P, name, fn)
        builtins.open = _virtual_open
        io.open = _virtual_open
        setattr(_io, "open", raw_io_open)
        setattr(io, "FileIO", GuardedFileIO)
        setattr(_io, "FileIO", GuardedFileIO)
        for (mod, name) in refused:
            setattr(mod, name, refuse(f"{mod.__name__}.{name}"))
        os.makedirs = makedirs
        os.mkdir = os_mkdir
        os.path.exists = path_exists
        os.path.isfile = path_isfile
        os.path.isdir = path_isdir
        yield overlay
    finally:
        for name, fn in saved_path.items():
            if fn is _MISSING:
                delattr(P, name)
            else:
                setattr(P, name, fn)
        builtins.open = orig_open
        io.open = orig_io_open
        setattr(_io, "open", orig_raw_io_open)
        setattr(io, "FileIO", orig_fileio)
        setattr(_io, "FileIO", orig_raw_fileio)
        for (mod, name), fn in refused.items():
            setattr(mod, name, fn)
        os.makedirs = orig_makedirs
        os.mkdir = orig_mkdir
        os.path.exists = orig_path_exists
        os.path.isfile = orig_path_isfile
        os.path.isdir = orig_path_isdir


def _first_diff_line(a: list[str], b: list[str]) -> int:
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x != y:
            return i
    return min(len(a), len(b)) + 1


def _describe(disk: bytes, new: bytes) -> str:
    parts = [f"disk {len(disk):,} B sha256 {hashlib.sha256(disk).hexdigest()[:12]} vs generated {len(new):,} B sha256 {hashlib.sha256(new).hexdigest()[:12]}"]
    if disk.replace(b"\r\n", b"\n") == new.replace(b"\r\n", b"\n"):
        parts.append("only line endings differ")
        return "; ".join(parts)
    if disk.lstrip(b"\xef\xbb\xbf") == new.lstrip(b"\xef\xbb\xbf"):
        parts.append("only the UTF-8 BOM differs")
        return "; ".join(parts)
    try:
        a = disk.decode("utf-8-sig").replace("\r\n", "\n").split("\n")
        b = new.decode("utf-8-sig").replace("\r\n", "\n").split("\n")
    except UnicodeDecodeError:
        parts.append("binary content differs")
        return "; ".join(parts)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    changed = sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")
    parts.append(f"{len(a)} vs {len(b)} lines, ~{changed} lines changed, first difference at line {_first_diff_line(a, b)}")
    diff = list(difflib.unified_diff(a, b, "disk", "generated", n=1, lineterm=""))
    shown = [ln if len(ln) <= 200 else ln[:200] + " ..." for ln in diff[:DIFF_LINES]]
    if len(diff) > DIFF_LINES:
        shown.append(f"... ({len(diff) - DIFF_LINES} more diff lines)")
    return "; ".join(parts) + "\n      " + "\n      ".join(shown)


def compare_with_disk(overlay: Overlay) -> tuple[list[Path], list[Mismatch]]:
    same: list[Path] = []
    bad: list[Mismatch] = []
    for k in sorted(overlay.files):
        p = overlay.display[k]
        new = overlay.files[k]
        on_disk = os.path.isfile(k)
        if new is None:
            if on_disk:
                bad.append(Mismatch(p, "would delete", "generator deletes a file that exists on disk"))
            else:
                same.append(p)
            continue
        if not on_disk:
            bad.append(Mismatch(p, "missing on disk", f"generated {len(new):,} B"))
            continue
        with open(k, "rb") as fh:
            disk = fh.read()
        if disk == new:
            same.append(p)
        else:
            bad.append(Mismatch(p, "differs", _describe(disk, new)))
    return same, bad


def _rel(p: Path, root: Path) -> str:
    try:
        return p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(p)


def run_check(
    name: str,
    generate: Callable[[], object],
    root: Path,
    required: tuple[tuple[Path, str], ...] = (),
) -> int:
    """Run ``generate`` under the write overlay and report outputs that do not match the disk."""
    for req, why in required:
        if not req.exists():
            print(f"[{name} --check] FAIL: required input missing: {req} ({why})", file=sys.stderr)
            return 2
    overlay = Overlay()
    try:
        with capture_writes(overlay):
            rc = generate()
    except SystemExit as exc:
        rc = exc.code
    except CheckRefused as exc:
        print(f"[{name} --check] FAIL: {exc}", file=sys.stderr)
        return 2
    except Exception:
        print(f"[{name} --check] FAIL: generator raised:", file=sys.stderr)
        traceback.print_exc()
        return 2
    if overlay.refusals:
        print(f"[{name} --check] FAIL: the generator caught a refused call: {overlay.refusals[0]}", file=sys.stderr)
        return 2
    if rc not in (None, 0):
        print(f"[{name} --check] FAIL: generator exited with {rc!r} (outputs below are from the partial run)", file=sys.stderr)
    same, bad = compare_with_disk(overlay)
    print(f"[{name} --check] {len(same) + len(bad)} outputs: {len(same)} identical, {len(bad)} not reproduced")
    for m in bad:
        print(f"  {m.status}: {_rel(m.path, root)}\n      {m.detail}")
    if rc not in (None, 0):
        return 2
    return 1 if bad else 0
