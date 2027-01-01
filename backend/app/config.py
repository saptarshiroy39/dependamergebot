from sizelib import time as st

APP_NAME = "dependamergebot API"
APP_VERSION = "0.1.0"

DEFAULT_DELAY_SECONDS = int(st.d(3))
MAX_DELAY_SECONDS = int(st.d(99) + st.h(23) + st.m(59) + st.s(59))
DEFAULT_METHOD = "squash"

STATE_COOKIE = "dm_state"
SESSION_COOKIE = "dm_session"
STATE_TTL = int(st.m(10))
SESSION_TTL = int(st.m(30))
