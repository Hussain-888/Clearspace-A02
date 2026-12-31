import hashlib
import importlib.util
import json
import os
import stat
import struct
import time
from pathlib import Path

LIMIT = 50000
RESERVED = {".git", ".local", ".clearspace-vault", ".svn", ".hg"}
GROUPS = {"node_modules", ".venv", "venv", ".pytest_cache", "dist", "build", ".next"}


def check_path(path):
    for part in [*reversed(path.parents), path]:
        if part.is_symlink() or part.is_junction():
            raise ValueError("Linked paths are protected.")


def workspace(path):
    raw = str(path).strip().strip('"')
    if not raw or ".." in Path(raw).parts:
        raise ValueError("Choose a specific test project without parent traversal.")
    root = Path(os.path.abspath(raw))
    if not root.is_dir() or root in (Path.home(), Path(root.anchor)):
        raise ValueError("Choose a specific test project folder.")
    check_path(root)
    if any(p.lower() in {".clearspace-vault", ".git", *GROUPS, "__pycache__"} for p in root.parts):
        raise ValueError("Choose the parent project, outside generated or reserved folders.")
    return root


def regular(path):
    info = path.lstat()
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def fingerprint(path):
    check_path(path)
    info = path.lstat()
    if not regular(path) or info.st_size > 8_000_000:
        raise ValueError("Expected an unshared regular file up to 8 MB.")
    return (
        info.st_dev,
        info.st_ino,
        info.st_mtime_ns,
        info.st_size,
        hashlib.sha256(path.read_bytes()).hexdigest(),
    )


def tree(path):
    """Collect only plain files, without crossing links, mounts or reserved folders."""
    pending, files, seen = [path], [], 0
    while pending:
        directory = pending.pop()
        for child in directory.iterdir():
            seen += 1
            if seen > LIMIT:
                raise ValueError("Folder exceeds the inspection limit.")
            if (
                child.is_symlink()
                or child.is_junction()
                or child.is_mount()
                or child.name.lower() in RESERVED
            ):
                raise ValueError("Linked, mounted or reserved content inside.")
            if child.is_dir():
                pending.append(child)
            elif regular(child):
                files.append(child)
            else:
                raise ValueError("Special or shared files inside.")
    return sorted(files)


def digest(path):
    check_path(path)
    if path.is_file():
        return fingerprint(path)[-1]
    if not path.is_dir():
        raise ValueError("Item unavailable.")
    total = hashlib.sha256()
    files = tree(path)
    for folder, subdirs, _ in os.walk(path):
        for subdir in sorted(subdirs):
            total.update(
                b"D" + (Path(folder) / subdir).relative_to(path).as_posix().encode() + b"\0"
            )
        subdirs.sort()
    for child in files:
        total.update(child.relative_to(path).as_posix().encode() + b"\0")
        with child.open("rb") as stream:
            total.update(hashlib.file_digest(stream, "sha256").digest())
    return total.hexdigest()


def bytecode(path):
    source = Path(importlib.util.source_from_cache(str(path)))
    if not source.exists() or Path(importlib.util.cache_from_source(str(source))) != path:
        raise ValueError("Missing source or different Python version")
    cache, original = fingerprint(path), fingerprint(source)
    header = path.read_bytes()[:17]
    if len(header) != 17 or header[:4] != importlib.util.MAGIC_NUMBER or header[16] & 127 != 99:
        raise ValueError("Unrecognized Python cache")
    flags, stamp, length = struct.unpack("<III", header[4:16])
    if flags == 0:
        match = stamp == (int(source.stat().st_mtime) & 0xFFFFFFFF) and length == original[3]
    else:
        match = flags in (1, 3) and importlib.util.source_hash(source.read_bytes()) == header[8:16]
    if not match:
        raise ValueError("Python cache metadata differs from its source")
    return f"Python cache matches {source.name}. Rebuilt on import.", (cache, original)


def read_json(path):
    fingerprint(path)
    return json.loads(path.read_text(encoding="utf-8-sig"))


def npm_evidence(path, files):
    project = path.parent
    manifest = project / "package.json"
    lock = project / "package-lock.json"
    installed = path / ".package-lock.json"
    specs = read_json(manifest)
    packages = read_json(lock)["packages"]
    actual = read_json(installed)["packages"]
    if not actual or not isinstance(actual, dict):
        raise ValueError("Empty installation record")
    for field in ("dependencies", "devDependencies", "optionalDependencies"):
        if specs.get(field, {}) != packages[""].get(field, {}):
            raise ValueError("Project and lockfile disagree")
    if not any(specs.get(k) for k in ("dependencies", "devDependencies", "optionalDependencies")):
        raise ValueError("No declared dependencies")
    roots = set()
    members = set(files)
    for name, details in actual.items():
        if (
            not isinstance(name, str)
            or not name.startswith("node_modules/")
            or "\\" in name
            or ".." in name.split("/")
            or ":" in name
            or "//" in name
            or details.get("link")
            or not details.get("version")
            or not details.get("integrity")
            or any(packages[name].get(k) != details[k] for k in ("version", "integrity"))
        ):
            raise ValueError("Unverified package record")
        package = project / name
        if (
            package / "package.json" not in members
            or read_json(package / "package.json")["version"] != details["version"]
        ):
            raise ValueError("Package version differs from lock")
        roots.add(package)
    if not isinstance(specs.get("dependencies", {}), dict) or any(
        "node_modules/" + name not in actual for name in specs.get("dependencies", {})
    ):
        raise ValueError("Missing declared package")
    for file in files:
        if file == installed:
            continue
        if (
            not roots.intersection(file.parents)
            or file.suffix.lower()
            in {
                ".pdf",
                ".doc",
                ".docx",
                ".xls",
                ".xlsx",
                ".pptx",
                ".sqlite",
                ".db",
                ".csv",
                ".ipynb",
            }
            or file.name.startswith(".env")
        ):
            raise ValueError("Unexpected or personal files inside dependencies")
    return fingerprint(manifest), fingerprint(lock)


def classify(path, inactive=False, files=None):
    """A failed evidence check always leaves the item in place."""
    try:
        if path.is_dir():
            check_path(path)
            files = tree(path) if files is None else files
            if not files:
                return "Empty folder. Nothing to recover.", None
            if path.name == "__pycache__":
                if len(list(path.iterdir())) != len(files) or any(
                    f.parent != path or f.suffix != ".pyc" for f in files
                ):
                    return "Mixed cache folder", None
                proofs = [bytecode(f)[1] for f in files]
                effort = sum(pair[1][3] for pair in proofs)
                extra = proofs
                reason = "All caches match Python sources. Rebuilt on import."
            elif path.name == ".pytest_cache":
                allowed = {
                    "CACHEDIR.TAG",
                    "README.md",
                    ".gitignore",
                    "v/cache/nodeids",
                    "v/cache/lastfailed",
                    "v/cache/stepwise",
                }
                if any(f.relative_to(path).as_posix() not in allowed for f in files):
                    return "Extra files inside test cache", None
                for f in files:
                    fingerprint(f)
                if (path / "README.md").exists() and not (
                    path / "README.md"
                ).read_bytes().startswith(b"# pytest cache directory #"):
                    return "Unrecognized test cache documentation", None
                if (path / ".gitignore").exists() and (
                    path / ".gitignore"
                ).read_text().strip().splitlines() != ["# Created by pytest automatically.", "*"]:
                    return "Unrecognized test cache ignore file", None
                for f in files:
                    if f.parent.name == "cache" and not isinstance(
                        read_json(f), (list, dict, type(None))
                    ):
                        return "Unrecognized test metadata", None
                if (
                    not (path / "CACHEDIR.TAG")
                    .read_bytes()
                    .startswith(b"Signature: 8a477f597d28d172789f06886806bc55")
                ):
                    return "Missing pytest signature", None
                if not isinstance(read_json(path / "v/cache/nodeids"), list):
                    return "Unexpected pytest metadata", None
                reason = "pytest cache signature and test index found. Next test run rebuilds the index. Previous test state is lost."
                effort, extra = 500, ()
            elif path.name == "node_modules":
                extra = npm_evidence(path, files)
                if not inactive:
                    return (
                        "Review installation first. Confirm the project is idle and contains no local package edits.",
                        None,
                    )
                reason = "npm version and lock records agree. Moving libraries may stop the app. Reinstall with npm ci if packages remain available."
                effort = 1000000
            else:
                return "Rebuild or usage uncertain. Inspect manually.", None
            size = sum(f.stat().st_size for f in files)
            return reason, (
                (path.stat().st_dev, path.stat().st_ino, size, digest(path)),
                (effort, extra),
            )
        if path.parent.name == "__pycache__" and path.suffix == ".pyc":
            return bytecode(path)
        return "Keep original or unrecognized content", None
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, RecursionError):
        return "Insufficient or inconsistent rebuild evidence. Keep in place.", None


def scan(folder, inactive=False):
    root = workspace(folder)
    pending, rows, seen = [root], [], 0
    while pending:
        directory = pending.pop()
        check_path(directory)
        for path in directory.iterdir():
            seen += 1
            if seen > LIMIT:
                raise ValueError("Choose a smaller test workspace (50,000 entries).")
            if path.name.lower() == ".clearspace-vault":
                continue
            proof, size, count, status = None, 0, 0, "protected"
            if (
                path.is_symlink()
                or path.is_junction()
                or path.is_mount()
                or path.name.lower() in RESERVED
            ):
                reason = "Linked, reserved or mounted item skipped"
            elif path.is_dir():
                if path.name not in GROUPS and path.name != "__pycache__":
                    pending.append(path)
                    continue
                try:
                    files = tree(path)
                    if path.name == "__pycache__" and (
                        len(files) < 2
                        or len(list(path.iterdir())) != len(files)
                        or any(
                            f.parent != path or f.suffix != ".pyc" or not classify(f)[1]
                            for f in files
                        )
                    ):
                        pending.append(path)
                        continue
                    size, count = sum(f.stat().st_size for f in files), len(files)
                    reason, proof = classify(path, inactive, files)
                    status = "review"
                    seen += count
                except (ValueError, OSError) as exc:
                    reason = f"Skipped folder. {exc}"
            elif regular(path):
                size, count = path.stat().st_size, 1
                reason, proof = classify(path)
            else:
                reason = "Special or shared file skipped"
            if seen > LIMIT:
                raise ValueError("Choose a smaller workspace (50,000 entries).")
            effort = proof[1][-2] if proof else 0
            age = max(0, int((time.time() - path.lstat().st_mtime) // 86400)) if proof else 0
            rows.append(
                dict(
                    effort=effort,
                    age_days=age,
                    path=path.relative_to(root).as_posix(),
                    size=size,
                    files=count,
                    reason=reason,
                    proof=proof,
                    eligible=bool(proof),
                    status="recommend" if proof else status,
                    inactive=inactive,
                )
            )
    return sorted(rows, key=lambda row: row["path"])
