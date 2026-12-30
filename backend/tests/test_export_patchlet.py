"""What export_patchlet.py saves must be what import_patchlet.py reads."""
import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sqlalchemy import select

from app import export_patchlet, import_patchlet
from app.db import Base, PatchletPage, PatchletUser, SessionLocal, engine, init_db

PICTURE = b"RIFF\x10\x00\x00\x00WEBPVP8 " + b"picture"
PREVIEW = "data:image/webp;base64," + base64.b64encode(PICTURE).decode()
S, N = (lambda v: {"stringValue": v}), (lambda v: {"integerValue": str(v)})


def doc(path, **fields):
    return {"name": f"projects/patchlet/databases/(default)/documents/users/{path}", **({"fields": fields} if fields else {})}


class Firebase:
    """Answers in two parts, like Firestore does with a longer list."""
    status = 200

    def __init__(self):
        self.lists = {
            export_patchlet.LOGINS: ("users", [{"localId": "ana", "email": "ana@example.com", "passwordHash": "secret"}, {"localId": "guest"}]),
            export_patchlet.USERS: ("documents", [doc("ana", name=S("Ana"), created=N(1780000000000), order={"arrayValue": {"values": [S("cover"), S("p1")]}}),
                                                  doc("lost"), doc("done", name=S("Done"), movedAt=N(5))]),
            export_patchlet.USERS + "/ana/pages": ("documents", [
                doc("ana/pages/cover", kind=S("cover"), updated=N(1780000000001), preview=S(PREVIEW), bg=S("lined")),
                doc("ana/pages/p1", kind=S("day"), date=S("2026-11-01"), updated=N(1780000000002),
                    items={"arrayValue": {"values": [{"mapValue": {"fields": {"x": {"doubleValue": 1.5}, "on": {"booleanValue": True}, "none": {"nullValue": None}}}}]}})]),
            export_patchlet.USERS + "/lost/pages": ("documents", [doc("lost/pages/back", updated=N(1780000000003), items={"arrayValue": {}})]),
        }

    def get(self, url, params, timeout):
        what, rows = self.lists[url]
        at = int(params.get("nextPageToken" if url == export_patchlet.LOGINS else "pageToken", 0))
        body = {what: rows[at:at + 1], **({"nextPageToken": str(at + 1)} if at + 1 < len(rows) else {})}
        return mock.Mock(status_code=self.status, json=lambda: body)


class Export(unittest.TestCase):
    def test_goes_straight_into_the_import(self):
        journals, logins, moved = export_patchlet.read(Firebase())
        self.assertEqual((sorted(journals), moved, logins), (["ana", "lost"], 1, [{"localId": "ana", "email": "ana@example.com"}]))
        Base.metadata.drop_all(engine)
        init_db()
        folder = Path(tempfile.mkdtemp(prefix="export-tests-"))
        (folder / "j.json").write_text(json.dumps(journals))
        (folder / "u.json").write_text(json.dumps({"users": logins}))
        count, problems = import_patchlet.run(str(folder / "j.json"), str(folder / "u.json"))
        self.assertEqual((count["people added"], count["pages added"], problems), (2, 3, []))
        with SessionLocal() as db:
            ana = db.get(PatchletUser, "ana")
            self.assertEqual((ana.name, ana.email, ana.page_order), ("Ana", "ana@example.com", ["cover", "p1"]))
            pages = {p.page_id: p for p in db.scalars(select(PatchletPage).where(PatchletPage.uid == "ana"))}
            self.assertEqual((pages["cover"].picture, pages["cover"].meta), (PICTURE, {"bg": "lined"}))
            self.assertEqual((pages["p1"].date, pages["p1"].items), ("2026-11-01", [{"x": 1.5, "on": True, "none": None}]))

    def test_no_permission(self):
        web = Firebase()
        web.status = 403
        with self.assertRaisesRegex(export_patchlet.ExportProblem, "may not read"):
            export_patchlet.read(web)


if __name__ == "__main__":
    unittest.main()
