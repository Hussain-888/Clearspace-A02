import py_compile
import tempfile
from pathlib import Path


def create(parent):
    parent = Path(parent)
    parent.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="Lab-", dir=parent))
    for name, count in [("helper", 4), ("inventory", 400)]:
        source = root / (name + ".py")
        source.write_text(f"items = {list(range(count))}\n", encoding="utf8")
        py_compile.compile(str(source), dfile=source.name, doraise=True)
    notes = root / "cache"
    notes.mkdir()
    (notes / "assignment-notes.txt").write_text("My original work")
    (root / "__pycache__" / "report.pdf").write_text("Keep these notes")
    (root / "__pycache__" / "orphan.cpython-312.pyc").write_bytes(b"unknown")
    (root / "grades.csv").write_text("name,grade\nExample,A")
    return root


def create_suite(parent):
    """Seed real Python caches and small synthetic project layouts with known labels."""
    import json

    root = create(parent)
    good = {
        f.relative_to(root).as_posix()
        for f in (root / "__pycache__").glob("*.pyc")
        if f.name.startswith(("helper.", "inventory."))
    }

    def write(name, content):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    for i in range(10):
        prefix = f"Lab {i+1:02}/"
        source = root / prefix / "compute.py"
        write(prefix + "compute.py", "values = " + str(list(range(40 * (i + 1)))) + "\n")
        cache = py_compile.compile(str(source), dfile="compute.py", doraise=True)
        good.add(Path(cache).relative_to(root).as_posix())
        write(prefix + "cache/notes.txt", "Keep my work")
        write(prefix + "records.csv", "item,value\npen,10")
        write(prefix + "__pycache__/wrong.pyc", "unverified")
        write(prefix + "report.docx", "Synthetic protected document placeholder")
    for name in ["Training", "Mixed"]:
        write(name + "/.pytest_cache/CACHEDIR.TAG", "Signature: 8a477f597d28d172789f06886806bc55")
        write(name + "/.pytest_cache/v/cache/nodeids", '["test_sum.py::test_add"]')
    good.add("Training/.pytest_cache")
    write("Mixed/.pytest_cache/assignment.pdf", "important")
    write("Site/build/notes.txt", "manual work")
    write("Site/.next/cache/data.bin", "unknown")
    write("Research/.venv/pyvenv.cfg", "example")
    write("Incomplete/node_modules/important.txt", "manual work")
    # Synthetic npm metadata used to exercise approval checks, never installed.
    spec = {"dependencies": {"sample": "1.0.0"}}
    package = {"version": "1.0.0", "integrity": "synthetic-test-value"}
    packages = {"node_modules/sample": package}
    write("Web/package.json", json.dumps(spec))
    write("Web/package-lock.json", json.dumps({"packages": {"": spec, **packages}}))
    write("Web/node_modules/.package-lock.json", json.dumps({"packages": packages}))
    write(
        "Web/node_modules/sample/package.json", json.dumps({"name": "sample", "version": "1.0.0"})
    )
    write("Web/node_modules/sample/index.js", "// test fixture")
    return root, good


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description="Create a new test workspace under a chosen parent")
    parser.add_argument("parent", nargs="?", default=".local/examples")
    print(create_suite(parser.parse_args().parent)[0].resolve())
