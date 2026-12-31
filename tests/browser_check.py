from pathlib import Path
import shutil, os, subprocess, sys, tempfile, py_compile
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as d, sync_playwright() as pw:
    base = Path(d)
    app = base / "A02"
    shutil.copytree(
        Path(__file__).resolve().parents[1],
        app,
        ignore=shutil.ignore_patterns(".local", "__pycache__", ".venv", ".git", ".clearspace-vault", "node_modules"),
    )
    work = base / "My own project"
    work.mkdir()
    src = work / "cost.py"
    src.write_text("total = 123")
    pyc = Path(py_compile.compile(str(src), doraise=True))
    original = pyc.read_bytes()
    notes = work / "my notes.txt"
    notes.write_text("keep this")
    server = subprocess.Popen(
        [sys.executable, "app.py", "--no-browser"],
        cwd=app,
        env=dict(os.environ, BROWSER="/bin/true"),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )

    def terminal(inputs):
        return subprocess.run(
            [sys.executable, "cli.py", str(work)],
            cwd=app,
            text=True,
            input=inputs,
            capture_output=True,
            check=True,
        ).stdout

    try:
        url = server.stdout.readline().decode().split()[1]
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROME_BIN"))
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.fill("#folder", str(work))
        page.click("#scan")
        page.get_by_text("1 recommended", exact=False).wait_for()
        assert pyc.name in terminal("x\n")
        page.get_by_role("button", name="Quarantine", exact=True).click()
        page.click("#cancel")
        assert pyc.exists()
        page.get_by_role("button", name="Quarantine", exact=True).click()
        page.click("#approve")
        page.get_by_text("held", exact=True).wait_for()
        assert not pyc.exists()
        assert "Restored" in terminal("r\n1\nYES\nx\n")
        assert pyc.read_bytes() == original
        print("PASS independent project: browser scan, cancel, move, CLI restore, identical bytes")
        assert "Quarantined" in terminal("q\n1\nYES\nx\n")
        assert not pyc.exists()
        page.click("#scan")
        page.click("#history")
        page.get_by_role("button", name="Restore", exact=True).click()
        page.click("#approve")
        page.get_by_text("Restored to the original path.", exact=True).wait_for()
        assert pyc.read_bytes() == original and notes.read_text() == "keep this"
        print("PASS CLI move, browser restore, original and notes intact")
        page.click("#sample")
        page.click("#scan")
        page.get_by_text("13 recommended", exact=False).wait_for()
        folder = Path(page.input_value("#folder"))
        page.click("#cleanup")
        boxes = page.locator(".pick input")
        assert boxes.count() == 13
        paths = [folder / label.inner_text() for label in page.locator(".pick span").all()[:2]]
        originals = [p.read_bytes() for p in paths]
        for i in range(2):
            boxes.nth(i).check()
        page.get_by_role("button", name="Review selection").click()
        assert all(p.name in page.inner_text("#detail") for p in paths)
        page.click("#cancel")
        assert [p.read_bytes() for p in paths] == originals
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.set_viewport_size({"width": 1280, "height": 800})
        page.get_by_role("button", name="Review selection").click()
        page.click("#approve")
        page.get_by_text("Quarantined 2 of 2", exact=False).wait_for()
        assert not any(p.exists() for p in paths)
        for remaining in (1, 0):
            page.get_by_role("button", name="Restore", exact=True).first.click()
            page.click("#approve")
            page.wait_for_function("n => document.querySelectorAll('.held').length === n", arg=remaining)
        assert [p.read_bytes() for p in paths] == originals
        print("PASS two-item plan, cancel, mobile width, quarantine and byte-identical restores")
        page.click("#review")
        page.fill('[aria-label="Filter by path"]', "Training")
        page.locator("#panel table button").first.click()
        page.click("#approve")
        page.get_by_text("held", exact=True).wait_for()
        page.click("#panel .danger")
        page.fill("#phrase", "DELETE Training/.pytest_cache")
        page.click("#approve")
        page.get_by_text("deleted", exact=True).wait_for()
        print("PASS browser confirmed deletion on generated test folder")
        page.click("#compare")
        page.get_by_text("77/77", exact=True).wait_for()
        assert not errors, errors
        print("PASS separate benchmark, no page exceptions")
        browser.close()
    finally:
        server.terminate()
        server.wait()
