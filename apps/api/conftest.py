"""Tests never touch real data: no hosted services, and a throwaway data folder.

Settings read apps/api/.env, which on a developer's machine holds real credentials, so the
environment is set before any application module is imported.
"""
import os
import tempfile

_data = tempfile.mkdtemp(prefix="swaneeti-tests-")
os.environ["SWANEETI_DATA_DIR"] = _data
for _name in ("SUPABASE_URL", "SUPABASE_SECRET_KEY", "DATABASE_URL", "SWANEETI_CORS_ORIGINS", "SWANEETI_ALLOWED_EMAILS"):
    os.environ[_name] = ""
os.environ["SWANEETI_ENV"] = "local"
