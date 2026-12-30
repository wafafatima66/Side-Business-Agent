r"""Tests for the parts of Patchlet and Product Shelf, and for what they must not break. Run them in the backend folder:

    .venv\Scripts\python.exe -m unittest discover -s tests -t .

They use a new SQLite file in a temporary folder, never your own database. For PostgreSQL, set TEST_DATABASE_URL to an
empty database whose name contains "test": its tables are dropped first.
"""
import os
import tempfile

_url = os.environ.get("TEST_DATABASE_URL", "")
if _url and "test" not in _url.rsplit("/", 1)[-1]:
    raise SystemExit('TEST_DATABASE_URL must be a database with "test" in its name')
_folder = tempfile.mkdtemp(prefix="backstage-tests-")
SKILLS = os.path.abspath("app/skills")
os.chdir(_folder)  # away from .env, so no real settings are used
os.makedirs("data", exist_ok=True)
os.environ.update(HOSTED="1", DB_NAME="", DATABASE_URL=_url or "sqlite:///data/test.db", ENABLE_SCHEDULER="false", WEBSITE_API_URL="",
                  WEBSITE_ADMIN_KEY="admin-key-for-tests", CODE_CRAFT_SPACE_API_KEY="ccs-key-for-tests", PRODUCT_SHELF_API_KEY="shelf-key-for-tests",
                  DASHBOARD_PASSWORD_HASH="00:00", TIMEZONE="Asia/Dhaka", SKILLS_DIR=SKILLS)
