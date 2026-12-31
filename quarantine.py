import os
import shutil
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path
from scanner import check_path, classify, digest, workspace


class Vault:
    def __init__(self, folder):
        self.folder = Path(folder).absolute()
        check_path(self.folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = self.folder / "history.sqlite"
        check_path(self.db)
        with closing(self.connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS moves (
                id TEXT PRIMARY KEY, root TEXT, path TEXT, digest TEXT,
                size INTEGER, state TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def connect(self):
        db = sqlite3.connect(self.db, isolation_level=None)
        db.row_factory = sqlite3.Row
        return db

    def validate(self, folder):
        root = workspace(folder)
        if self.folder.is_relative_to(root) or root.is_relative_to(self.folder):
            raise ValueError("Keep the vault separate from the test folder.")
        return root

    def location(self, root):
        # The vault stays on the source volume even when SQLite is on another drive.
        if self.folder.stat().st_dev == root.stat().st_dev:
            return self.folder
        local = root / ".clearspace-vault"
        check_path(local)
        return local

    def held_path(self, root, key):
        if uuid.UUID(key).hex != key:
            raise ValueError("Invalid history identifier.")
        check_path(self.folder)
        return self.location(root) / key

    def history(self, root):
        with closing(self.connect()) as db:
            self.reconcile(db, root)
            rows = db.execute("SELECT * FROM moves WHERE root=? ORDER BY rowid DESC", (str(root),))
            return [dict(row) for row in rows]

    def reconcile(self, db, root):
        """Resolve interrupted operations from observed files without deleting either copy."""
        db.execute(
            "UPDATE moves SET state='review' WHERE root=? AND state='deleting'", (str(root),)
        )
        entries = db.execute(
            "SELECT * FROM moves WHERE root=? AND state IN ('moving','restoring','review')",
            (str(root),),
        ).fetchall()
        for entry in entries:
            held = self.held_path(root, entry["id"])
            original = root / entry["path"]
            state = "review"
            try:
                check_path(original)
                if held.exists() and digest(held) == entry["digest"]:
                    state = "held"
                elif not held.exists() and digest(original) == entry["digest"]:
                    state = "restored" if entry["state"] == "restoring" else "in place"
            except (ValueError, OSError):
                pass
            db.execute("UPDATE moves SET state=? WHERE id=?", (state, entry["id"]))

    def check_move(self, folder, row):
        """Read-only preflight, repeated immediately before each transfer."""
        if not row["eligible"]:
            raise ValueError("An eligible item and explicit approval are required.")
        root = self.validate(folder)
        path = root / row["path"]
        if ".." in path.parts or not path.is_relative_to(root):
            raise ValueError("Outside workspace.")
        check_path(path)
        if not path.exists():
            raise ValueError("Missing item. Scan again.")
        proof = classify(path, row.get("inactive", False))[1]
        if not proof or proof != row["proof"]:
            raise ValueError("The cache or source changed. Scan again.")
        return root, path, proof

    def move(self, folder, row, approved=False):
        if approved is not True:
            raise ValueError("Explicit approval is required.")
        root, path, proof = self.check_move(folder, row)
        key = uuid.uuid4().hex
        target = self.held_path(root, key)
        target.parent.mkdir(exist_ok=True, mode=0o700)
        if path.stat().st_dev != target.parent.stat().st_dev:
            raise ValueError("Cannot move across volumes.")
        with closing(self.connect()) as db:
            db.execute(
                "INSERT INTO moves(id,root,path,digest,size,state) VALUES(?,?,?,?,?,?)",
                (key, str(root), row["path"], proof[0][-1], row["size"], "moving"),
            )
            transfer(db, key, path, target, "held")
        return key

    def restore(self, folder, key, approved=False):
        root = self.validate(folder)
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT * FROM moves WHERE root=? AND id=? AND state='held'", (str(root), key)
            ).fetchone()
            if not row or approved is not True:
                raise ValueError("Select a held item and approve restore.")
            destination = root / row["path"]
            if ".." in destination.parts or not destination.is_relative_to(root):
                raise ValueError("Outside workspace.")
            check_path(destination)
            if not destination.parent.is_dir():
                raise ValueError("Recreate the missing original parent folder first.")
            if destination.exists():
                raise ValueError("Restore blocked. A newer file occupies this path.")
            source = self.held_path(root, key)
            if digest(source) != row["digest"]:
                raise ValueError("Held copy has changed.")
            db.execute("UPDATE moves SET state='restoring' WHERE id=?", (key,))
            transfer(db, key, source, destination, "restored")

    def purge(self, folder, key, approved, phrase):
        root = self.validate(folder)
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT * FROM moves WHERE root=? AND id=? AND state='held'", (str(root), key)
            ).fetchone()
            if not row or approved is not True or phrase != "DELETE " + row["path"]:
                raise ValueError("Deletion requires the exact confirmation phrase.")
            path = self.held_path(root, key)
            if digest(path) != row["digest"]:
                raise ValueError("Held content changed. Deletion blocked.")
            db.execute("UPDATE moves SET state='deleting' WHERE id=?", (key,))
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
            except OSError:
                db.execute("UPDATE moves SET state='review' WHERE id=?", (key,))
                raise
            db.execute("UPDATE moves SET state='deleted' WHERE id=?", (key,))


def transfer(db, key, source, destination, state):
    check_path(destination)
    if destination.exists():
        raise ValueError("Destination already exists.")
    if source.is_dir():
        source.rename(destination)
    else:
        os.link(source, destination)
        source.unlink()
    db.execute("UPDATE moves SET state=? WHERE id=?", (state, key))
