import requests
import config
import json
import os
import math
import time
import zipfile
import shutil

session = requests.Session()
headers = {}
freshLoad = True
base_url = "https://www.myanonamouse.net"
data_dir = "storage"
tmp_dir = "tmp"
storage_path = "storage/data.json"
data = {}

# Create data and tmp directories
if not os.path.exists(data_dir):
    os.mkdir(data_dir)
if not os.path.exists(tmp_dir):
    os.mkdir(tmp_dir)

# Load previously saved data
if os.path.exists(storage_path):
    with open(storage_path, 'rb') as f:
        data = json.loads(f.read())
        freshLoad = False

# Save data to prevent constant unneeded requests
def saveDataFile() -> bool:
    data['lastSaved'] = time.time()
    with open(storage_path, 'w') as f:
        json.dump(data, f)

def getUserDetails() -> dict:
    headers["cookie"] = f"mam_id={config.MAM_ID}"
    response = session.get(
            f"{base_url}/jsonLoad.php?snatch_summary", 
            headers=headers
        )

    # Invalid MAM_ID?
    if response.status_code != 200:
        return

    return response.json()

def getSnatchListIds(user: dict, type: str = 'sSat') -> list:
    results = []
    iteration = 0
    keepGoing = True
    previous = None
    
    # Increment through snatched until no results
    while keepGoing:
        response = session.get(
            f"{base_url}/json/loadUserDetailsTorrents.php?uid={user['uid']}&type={type}&iteration={str(iteration)}",
            headers=headers
        )
        unix = time.time()

        cur = response.json()
        # No results remaining, or unsat (returns all at once) - not sure if this is the case for users with 200 limit?
        if not cur['rows']:
            keepGoing = False
            continue
        
        # Filter ids from results
        ids = []
        for row in cur['rows']:
            ids.append(row['id'])

        # Ensure its not the same as last result
        if ids == previous:
            keepGoing = False
            continue

        previous = ids
        results.extend(ids)
        iteration += 1

    return results

def parse_size_to_bytes(size_str: str) -> int:
    """
    Parse MAM API size string (e.g., "310.9 KiB", "1.5 GiB") to bytes.
    Returns 0 if parsing fails.
    """
    if not size_str:
        return 0

    try:
        # Remove extra spaces and split into number and unit
        parts = size_str.strip().split()
        if len(parts) != 2:
            return 0

        value = float(parts[0])
        unit = parts[1].upper()

        # Convert to bytes based on unit
        multipliers = {
            'B': 1,
            'KB': 1000,
            'KIB': 1024,
            'MB': 1000 ** 2,
            'MIB': 1024 ** 2,
            'GB': 1000 ** 3,
            'GIB': 1024 ** 3,
            'TB': 1000 ** 4,
            'TIB': 1024 ** 4,
        }

        multiplier = multipliers.get(unit, 0)
        return int(value * multiplier)
    except (ValueError, AttributeError):
        return 0

def getTorrents(snatched: list = [], amount: int = 100):
    """
    Search for torrents from MAM API.
    Returns list of torrent dicts with {id, size} sorted by size (smallest first).
    Filters out torrents larger than MAMD_MAX_TORRENT_SIZE (if configured).
    """
    keepGoing = True
    iteration = 0
    results = []
    seen_ids = set()

    # Convert max size from MB to bytes (0 = no limit)
    max_size_bytes = config.MAMD_MAX_TORRENT_SIZE * 1024 * 1024 if config.MAMD_MAX_TORRENT_SIZE > 0 else 0

    while keepGoing:
        config.SEARCH['perpage'] = 100
        config.SEARCH['tor']['startNumber'] = iteration

        # Use search endpoint
        response = session.post(
            f"{base_url}/tor/js/loadSearchJSONbasic.php",
            headers=headers,
            json=config.SEARCH
        )

        cur = response.json()

        # Stop loop if error occurs
        if 'error' in cur:
            keepGoing = False
            continue

        page_amt = len(cur['data'])
        print(f"Checking torrents {iteration}-{iteration+page_amt}")

        # Sort through data
        for torrent in cur['data']:
            id = str(torrent['id'])

            # Check if snatched already
            if id in snatched or id in seen_ids:
                continue

            # Parse size
            size_str = torrent.get('size', '0')
            size_bytes = parse_size_to_bytes(size_str)

            # Skip if torrent exceeds max size limit
            if max_size_bytes > 0 and size_bytes > max_size_bytes:
                print(f"Skipping torrent {id} - size {size_str} exceeds limit of {config.MAMD_MAX_TORRENT_SIZE} MB")
                continue

            # Add torrent info if desired count hasn't been reached
            if len(results) < amount:
                results.append({
                    'id': id,
                    'size': size_bytes  # Size in bytes
                })
                seen_ids.add(id)

        iteration += page_amt

        # Stop search if desired count reached or no more results
        if len(results) >= amount:
            keepGoing = False

    # Sort by size (smallest first) to prioritize easier-to-seed torrents
    results.sort(key=lambda x: x['size'])

    if max_size_bytes > 0:
        print(f"Found {len(results)} torrents within size limit of {config.MAMD_MAX_TORRENT_SIZE} MB")

    return results

def downloadBatch(torrents: list) -> list:
    """
    Download torrents from MAM in batches.
    Args:
        torrents: List of dicts with {id, size}
    Returns list of paths to extracted .torrent files.
    All temporary files are stored in tmp/ directory.
    """
    torrent_files = []

    # Download in batches, the site only allows 100 at a time
    for i in range(0, len(torrents), 100):
        batch = torrents[i:i + 100]
        tids = '&'.join([f'tids[]={t["id"]}' for t in batch])

        response = session.get(
            f"{base_url}/DownloadZips.php?type=batch&{tids}",
            headers={**headers, "Content-Type": "application/x-zip"},
            timeout=30
        )

        # Write result to zip file in tmp/
        zip_path = os.path.join(tmp_dir, f"batch_{time.time()}.zip")
        with open(zip_path, 'wb') as f:
            f.write(response.content)

        # Extract torrent files to tmp/
        print(f"Extracting {zip_path}")
        with zipfile.ZipFile(zip_path, 'r') as zf:
            # Extract to temporary location in tmp_dir
            extract_dir = os.path.join(tmp_dir, f"extracted_{time.time()}")
            zf.extractall(extract_dir)

            # Collect all .torrent files
            for root, dirs, files in os.walk(extract_dir):
                for file in files:
                    if file.endswith('.torrent'):
                        torrent_files.append(os.path.join(root, file))

        # Delete zip file (will be cleaned up with tmp/ anyway)
        os.remove(zip_path)
        print(f"Deleted zip: {zip_path}")

        time.sleep(5)

    return torrent_files

# ---------- QBITTORRENT INTEGRATION ----------

def login_qb(qb_session: requests.Session) -> bool:
    """Login to qBittorrent and return success status"""
    if not config.QBT_USERNAME or not config.QBT_PASSWORD:
        print("QBT_USERNAME or QBT_PASSWORD not set in environment")
        return False

    qb_session.headers.update({"Referer": f"{config.QBT_BASE_URL}/"})

    try:
        resp = qb_session.post(
            f"{config.QBT_BASE_URL}/api/v2/auth/login",
            data={"username": config.QBT_USERNAME, "password": config.QBT_PASSWORD},
            timeout=10,
        )
        if resp.text.strip() != "Ok.":
            print(f"qBittorrent login failed: {resp.status_code} {resp.text}")
            return False
        return True
    except Exception as e:
        print(f"Error connecting to qBittorrent: {e}")
        return False

def get_seeding_torrents(qb_session: requests.Session) -> list:
    """Get list of all seeding torrents from qBittorrent"""
    try:
        resp = qb_session.get(
            f"{config.QBT_BASE_URL}/api/v2/torrents/info",
            params={"filter": "seeding"},
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"Error fetching seeding torrents: {e}")
        return []

def count_new_mam_torrents(qb_session: requests.Session) -> tuple:
    """
    Count MAM torrents in qBittorrent.
    Returns (total_mam_count, new_mam_count) where new = seeding < threshold days
    """
    torrents = get_seeding_torrents(qb_session)

    three_days_sec = config.MAMD_SEEDING_DAYS_THRESHOLD * 24 * 60 * 60
    mam_total = 0
    mam_new = 0

    for t in torrents:
        tracker = str(t.get("tracker", "")).lower()
        if config.MAMD_MAM_TRACKER_SUBSTRING not in tracker:
            continue

        mam_total += 1
        seeding_time = int(t.get("seeding_time", 0))

        if 0 <= seeding_time < three_days_sec:
            mam_new += 1

    return mam_total, mam_new

def add_torrents_to_qb(qb_session: requests.Session, torrent_files: list) -> int:
    """
    Add torrent files to qBittorrent with configured category.
    Returns count of successfully added torrents.
    """
    added_count = 0

    for torrent_path in torrent_files:
        try:
            with open(torrent_path, 'rb') as f:
                files = {'torrents': f}
                data = {'category': config.MAMD_QBT_CATEGORY}

                resp = qb_session.post(
                    f"{config.QBT_BASE_URL}/api/v2/torrents/add",
                    files=files,
                    data=data,
                    timeout=10,
                )

                if resp.text.strip() == "Ok.":
                    added_count += 1
                    print(f"Added torrent: {os.path.basename(torrent_path)}")
                else:
                    print(f"Failed to add torrent: {os.path.basename(torrent_path)} - {resp.text}")
        except Exception as e:
            print(f"Error adding torrent {torrent_path}: {e}")

    return added_count

def cleanup_tmp_directory():
    """
    Clean up all temporary files and directories in tmp/.
    Called after processing is complete.
    """
    try:
        if os.path.exists(tmp_dir):
            for item in os.listdir(tmp_dir):
                item_path = os.path.join(tmp_dir, item)
                try:
                    if os.path.isfile(item_path):
                        os.remove(item_path)
                        print(f"Cleaned up file: {item_path}")
                    elif os.path.isdir(item_path):
                        shutil.rmtree(item_path)
                        print(f"Cleaned up directory: {item_path}")
                except Exception as e:
                    print(f"Could not clean up {item_path}: {e}")
    except Exception as e:
        print(f"Error during tmp cleanup: {e}")

# ---------- TELEGRAM NOTIFICATIONS ----------

def sendTelegramMessage(content: str = None, fields: dict = None):
    # Skip if not configured
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        return

    # Build message text
    lines = ["📚 MyAnonaMouse Helper"]

    if content:
        lines.append("")
        lines.append(content)

    # Add fields as key-value pairs
    if fields:
        lines.append("")
        for name, value in fields.items():
            lines.append(f"{name}: {value}")

    message_text = "\n".join(lines)

    # Send to Telegram
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": config.TELEGRAM_CHAT_ID,
        "text": message_text,
        "disable_web_page_preview": True,
    }

    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
    except Exception as e:
        print(f"Error sending Telegram message: {e}")

def main():
    # Check if we can get user details correctly
    user = getUserDetails()
    if not user:
        print("Invalid MyAnonaMouse session ID provided, set MAMD_MAM_ID environment variable")
        return

    # Create data file with base data if doesn't exist
    if not data:
        data["lastDonate"] = 0
        data["statsLastSend"] = 0
        data["lastMonitorNotification"] = 0
        data["lastStatusBelow"] = False
        saveDataFile()

    # Initialize qBittorrent session
    qb_session = requests.Session()
    qb_logged_in = login_qb(qb_session)

    # ---------- MONITOR QBITTORRENT FOR LOW SEED COUNT ----------
    if qb_logged_in:
        mam_total, mam_new = count_new_mam_torrents(qb_session)
        print(f"qBittorrent: {mam_new} new MAM torrents (< {config.MAMD_SEEDING_DAYS_THRESHOLD} days), {mam_total} total MAM torrents")

        below_threshold = mam_new < config.MAMD_MIN_NEW_MAM_SEEDING
        should_notify = False

        if below_threshold:
            # If we just dropped below threshold, notify immediately
            if not data.get("lastStatusBelow", False):
                should_notify = True
            # Or if we've been below for a while, remind once per cooldown
            elif time.time() - data.get("lastMonitorNotification", 0) >= config.MAMD_NOTIFY_COOLDOWN_SEC:
                should_notify = True

        if should_notify:
            sendTelegramMessage(
                content=f"⚠️ MAM new-seed count below target",
                fields={
                    f"New MAM torrents (< {config.MAMD_SEEDING_DAYS_THRESHOLD} days)": str(mam_new),
                    "Target new MAM torrents": str(config.MAMD_MIN_NEW_MAM_SEEDING),
                    "Total MAM torrents seeding": str(mam_total)
                }
            )
            data["lastMonitorNotification"] = time.time()

        data["lastStatusBelow"] = below_threshold
        saveDataFile()

    # ---------- STANDARD MAM OPERATIONS ----------
    unsat = user['unsat']['count']
    limit = user['unsat']['limit']

    # Send a webhook containing stats
    if config.STATS_NOTIFICATION_INTERVAL:
        elapsed = time.time() - data["statsLastSend"]
        if elapsed > config.STATS_NOTIFICATION_INTERVAL:
            # Calculate their ratio
            uploaded = user["uploaded_bytes"]
            downloaded =  user["downloaded_bytes"]
            ratio =  math.inf if downloaded == 0 else uploaded / downloaded

            sendTelegramMessage(fields={
                "Uploaded": user['uploaded'],
                "Downloaded": user['downloaded'],
                "Ratio": f"{ratio:.2f}"
            })

            data["statsLastSend"] = time.time()
            saveDataFile()

    # Spend free bonus points
    if config.AUTO_SPEND_POINTS:
        r = session.get(
            f"{base_url}/json/bonusBuy.php/?spendtype=upload&amount=Max Affordable ", 
            headers=headers
        ).json()

        # Extract results and send to telegram
        if r["success"]:
            sendTelegramMessage(content="{} GB upload credit purchased.".format(r["amount"]))

    # Calculate how many torrents we can/should add
    mam_available = limit - unsat  # How many more MAM allows

    # If qBittorrent is available, calculate how many we need to reach target
    if qb_logged_in:
        qb_needed = max(0, config.MAMD_MIN_NEW_MAM_SEEDING - mam_new)
        # Take minimum of MAM limit and qBittorrent need
        amount = min(mam_available, qb_needed)
        print(f"qBittorrent needs {qb_needed} more torrents to reach target of {config.MAMD_MIN_NEW_MAM_SEEDING}")
    else:
        amount = mam_available

    # Skip if no torrents should be added
    if amount <= 0:
        if unsat >= limit:
            print(f"You've reached your unsaturated torrent limit, not continuing.")
        else:
            print(f"Already at or above target of {config.MAMD_MIN_NEW_MAM_SEEDING} new MAM torrents.")
        return

    # Create a list which we can check ids against to avoid duplicates
    skip_ids = []
    for value in config.SKIP:
        count = user[value]['count']
        # Do the check if not saved or saved count differs from last check
        if value not in data or count != len(data[value]):
            print(f"Storing {count} items from {value} list")
            data[value] = getSnatchListIds(user, value)
            saveDataFile()
        skip_ids.extend(data[value])

    skip_ids = list(set(skip_ids))

    # Browse for torrents (sorted by size, smallest first)
    print(f"Searching for {amount} smallest torrents matching criteria...")
    torrents = getTorrents(skip_ids, amount)

    # Download grabbed torrents and add to qBittorrent
    if torrents:
        print(f"Downloading {len(torrents)} torrents (smallest first for better seeding)")
        torrent_files = downloadBatch(torrents)

        # Add torrents to qBittorrent if available and logged in
        if torrent_files and qb_logged_in:
            print(f"Adding {len(torrent_files)} torrents to qBittorrent")
            added_count = add_torrents_to_qb(qb_session, torrent_files)

            if added_count > 0:
                sendTelegramMessage(
                    content=f"✅ Auto-download complete",
                    fields={
                        "Torrents added to qBittorrent": str(added_count),
                        "Category": config.MAMD_QBT_CATEGORY
                    }
                )

            # Clean up all temporary files in tmp/
            print("Cleaning up temporary files...")
            cleanup_tmp_directory()

        elif torrent_files and not qb_logged_in:
            print(f"Warning: Downloaded {len(torrent_files)} torrents but could not connect to qBittorrent")
            # Still clean up tmp even if qBittorrent failed
            cleanup_tmp_directory()

if __name__ == "__main__":
    main()
