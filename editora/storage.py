"""Small, symlink-aware writes for local project data files."""
import json
import os
import tempfile


class UnsafePath(ValueError):
    """The requested write is outside the project or traverses a symlink."""


def _checked_parent(root, path):
    root_abs = os.path.abspath(root)
    if os.path.realpath(root_abs) != root_abs:
        raise UnsafePath("refusing to write through a symbolic link in the project root")
    target = os.path.abspath(path)
    try:
        if os.path.commonpath((root_abs, target)) != root_abs:
            raise UnsafePath("refusing to write outside the project directory")
    except ValueError as e:
        raise UnsafePath("refusing to write outside the project directory") from e

    rel_parent = os.path.relpath(os.path.dirname(target), root_abs)
    parent = root_abs
    if rel_parent != ".":
        for part in rel_parent.split(os.sep):
            parent = os.path.join(parent, part)
            if os.path.islink(parent):
                raise UnsafePath("refusing to write through a symbolic link")
            if not os.path.isdir(parent):
                raise UnsafePath("project data directory is missing")
    if os.path.islink(target):
        raise UnsafePath("refusing to write through a symbolic link")
    return target, parent


def atomic_write_text(root, path, text, mode=0o600):
    """Atomically replace a regular project file without following symlinks."""
    target, parent = _checked_parent(root, path)
    fd, tmp = tempfile.mkstemp(prefix=".editora-", suffix=".tmp", dir=parent)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, target)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def atomic_write_json(root, path, value, mode=0o600):
    atomic_write_text(root, path, json.dumps(value, ensure_ascii=False, indent=1) + "\n", mode=mode)
