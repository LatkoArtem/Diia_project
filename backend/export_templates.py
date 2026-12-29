"""
Друкує те, що віддає GET /templates. Демо в браузері показує договір із цього файлу одразу,
не чекаючи, поки запуститься Python: python backend/export_templates.py > frontend/src/browser/templates.json
"""
import json
import os
import sys
import tempfile

os.environ["DATABASE_FILE"] = os.path.join(tempfile.mkdtemp(), "export.db")
os.environ["LLM_API_KEY"] = ""

import database  # noqa: E402
import main  # noqa: E402
import templates_importer  # noqa: E402

database.Base.metadata.create_all(bind=database.engine)
with database.SessionLocal() as db:
    templates_importer.run_auto_import(db)
    sys.stdout.buffer.write(json.dumps(main.get_templates(db), ensure_ascii=False).encode())
