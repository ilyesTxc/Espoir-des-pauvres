"""Settings of the tests (pytest and the CI).

Production-like whatever the .env says (DEBUG false, so the HTTPS settings are on), with a
throwaway secret key made for each run: the tests behave the same on every machine and never need
the real key. The database still comes from the environment or the .env (SQLite by default,
MySQL with DB_ENGINE=mysql).
"""

import os
import secrets

os.environ["DEBUG"] = "0"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(50)

from config.settings import *  # noqa: E402, F403
