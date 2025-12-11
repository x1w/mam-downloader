import os

# ---------- SESSION ----------
# MyAnonaMouse session cookie
# Create one here: https://www.myanonamouse.net/preferences/index.php?view=security
MAM_ID = os.environ.get("MAMD_MAM_ID", "")

# ---------- TELEGRAM NOTIFICATIONS ----------
TELEGRAM_BOT_TOKEN = os.environ.get("MAMD_TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("MAMD_TELEGRAM_CHAT_ID", "")
# Time in seconds to wait between statistics updates (0 to disable)
STATS_NOTIFICATION_INTERVAL = int(os.environ.get("MAMD_STATS_NOTIFICATION_INTERVAL", "3600"))

# ---------- AUTOMATIONS ----------
# Automatically extract downloaded torrents to specified directory (leave blank to disable)
AUTO_EXTRACT_DIR = os.environ.get("MAMD_AUTO_EXTRACT_DIR", "")
# Automatically delete batch archive files once extracted
AUTO_DEL_BATCH = os.environ.get("MAMD_AUTO_DEL_BATCH", "True").lower() == "true"
# Automatically spend remaining bonus points on upload
AUTO_SPEND_POINTS = os.environ.get("MAMD_AUTO_SPEND_POINTS", "False").lower() == "true"

# ---------- TORRENT SEARCH CRITERIA ----------
# More information: https://www.myanonamouse.net/api/endpoint.php/1/tor/js/loadSearchJSONbasic.php
# Categories to skip: sSat, unsat, inactHnr, inactUnsat, upInact, inactSat, seedUnsat, seedHnr, leeching, upAct
SKIP = os.environ.get("MAMD_SKIP", "sSat,unsat").split(",")

# Search type: fl-VIP, fl, nVIP, VIP, nMeta, inactive, active, all
SEARCH_TYPE = os.environ.get("MAMD_SEARCH_TYPE", "fl-VIP")
# Size filters (0 to disable)
MIN_SIZE = int(os.environ.get("MAMD_MIN_SIZE", "0"))
MAX_SIZE = int(os.environ.get("MAMD_MAX_SIZE", "0"))
# Size unit: 1 = Byte, 1024 = KiB, 1048576 = MiB, 1073741824 = GiB
SIZE_UNIT = int(os.environ.get("MAMD_SIZE_UNIT", "1048576"))

SEARCH = {
    "tor": {
        "searchType": SEARCH_TYPE,
        "minSize": MIN_SIZE,
        "maxSize": MAX_SIZE,
        "unit": SIZE_UNIT
    }
}
