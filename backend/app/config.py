import os

from dotenv import load_dotenv
from sizelib import time as st

load_dotenv()

APP_NAME = "dependamergebot API"
APP_VERSION = "0.1.0"
APP_SLUG = os.getenv("GITHUB_APP_SLUG", "dependamergebot")

DEFAULT_DELAY_SECONDS = int(st.d(3))
MAX_DELAY_SECONDS = int(st.d(99) + st.h(23) + st.m(59) + st.s(59))
DEFAULT_METHOD = "merge"

STATE_COOKIE = "dm_state"
SESSION_COOKIE = "dm_session"
STATE_TTL = int(st.m(10))
SESSION_TTL = int(st.h(6))

DATABASE_URL = os.getenv("DATABASE_URL", "")
FRONTEND_URL = os.getenv("FRONTEND_URL", "").rstrip("/")
GITHUB_APP_ID = os.getenv("GITHUB_APP_ID", "")
GITHUB_CLIENT_ID = os.getenv("GITHUB_CLIENT_ID", "")
GITHUB_CLIENT_SECRET = os.getenv("GITHUB_CLIENT_SECRET", "")
GITHUB_PRIVATE_KEY = os.getenv("GITHUB_PRIVATE_KEY", "").replace("\\n", "\n")
CRON_SECRET = os.getenv("CRON_SECRET", "")
