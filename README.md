# MAM Downloader with qBittorrent Integration

Automated monitoring and downloading system for MyAnonaMouse (MAM) torrents with direct qBittorrent integration and Telegram notifications.

## Features

- **Automated Monitoring**: Continuously monitors qBittorrent for "new" MAM torrents (< configurable days seeding)
- **Smart Alerts**: Sends Telegram notifications when new torrent count falls below threshold
- **Auto-Download**: Automatically downloads torrents from MAM based on search criteria
- **Direct Integration**: Adds downloaded torrents directly to qBittorrent with custom category
- **Intelligent Tracking**: Avoids re-downloading already snatched torrents
- **Flexible Configuration**: All settings via environment variables for security
- **Statistics**: Optional periodic ratio and statistics notifications

## Installation

You can run MAM Downloader either as a Docker container (recommended) or as a standalone Python script.

### Option 1: Docker Deployment (Recommended)

**Benefits:**
- Runs through same VPN as qBittorrent (via gluetun network sharing)
- Isolated environment with all dependencies
- Easy integration with existing Docker stack
- Automatic restarts and scheduling via Docker

#### 1. Add to your docker-compose.yml

Add the mam-downloader service to your existing `docker-compose.yml`:

```yaml
  mam-downloader:
    build: /opt/automations/mam-downloader
    container_name: mam-downloader
    restart: unless-stopped
    network_mode: "service:gluetun"  # Routes through VPN
    depends_on:
      - gluetun
      - qbittorrent
    environment:
      # MAM Session
      - MAMD_MAM_ID=${MAMD_MAM_ID}
      # Telegram
      - MAMD_TELEGRAM_BOT_TOKEN=${TELEGRAM_BOT_TOKEN}
      - MAMD_TELEGRAM_CHAT_ID=${TELEGRAM_CHAT_ID}
      # qBittorrent (via localhost on shared network)
      - QBT_BASE_URL=http://127.0.0.1:8080
      - QBT_USERNAME=${QBT_USERNAME}
      - QBT_PASSWORD=${QBT_PASSWORD}
      - MAMD_QBT_CATEGORY=mam-auto
      # Monitoring
      - MAMD_MIN_NEW_MAM_SEEDING=130
      - MAMD_SEEDING_DAYS_THRESHOLD=3
      - MAMD_NOTIFY_COOLDOWN_SEC=3600
      # Search
      - MAMD_SKIP=sSat,unsat
      - MAMD_SEARCH_TYPE=fl-VIP
      - TZ=America/New_York
    volumes:
      - /srv/dev-disk-by-uuid-ea11996d-71d4-488a-ae6d-da507b74de1b/data/appdata/mam-downloader/storage:/app/storage
      - /srv/dev-disk-by-uuid-ea11996d-71d4-488a-ae6d-da507b74de1b/data/appdata/mam-downloader/logs:/app/logs
```

See `docker-compose.example.yml` for the complete service definition.

#### 2. Add environment variables to your `.env` file

```bash
# MAM Downloader Configuration
MAMD_MAM_ID=your_mam_session_cookie
QBT_USERNAME=admin
QBT_PASSWORD=your_password
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
```

#### 3. Create data directories

```bash
mkdir -p /srv/dev-disk-by-uuid-ea11996d-71d4-488a-ae6d-da507b74de1b/data/appdata/mam-downloader/{storage,logs}
```

#### 4. Build and start the container

```bash
cd /path/to/your/docker-compose.yml
docker-compose build mam-downloader
docker-compose up -d mam-downloader
```

#### 5. Set up cron in the container

The container runs as a long-lived service. To run it on a schedule, use one of these options:

**Option A: Docker restart policy with external cron**
```bash
# Add to host crontab
0 * * * * docker restart mam-downloader
```

**Option B: Run as cron inside container (modify Dockerfile)**
```dockerfile
# Add to Dockerfile
RUN apt-get update && apt-get install -y cron
COPY crontab /etc/cron.d/mam-downloader
CMD ["cron", "-f"]
```

#### 6. View logs

```bash
# Container logs
docker logs -f mam-downloader

# Application logs
docker exec mam-downloader tail -f /app/logs/cron.log
```

---

### Option 2: Standalone Python Script

#### 1. Clone the repository

```bash
cd /opt/automations
git clone <repository-url> mam-downloader
cd mam-downloader
```

#### 2. Install dependencies

```bash
pip3 install -r requirements.txt
```

#### 3. Configure environment variables

```bash
# Copy example configuration
cp .env.example /opt/automations/mam_downloader.env

# Edit with your settings
nano /opt/automations/mam_downloader.env
```

**Required variables:**
- `MAMD_MAM_ID` - Your MAM session cookie
- `MAMD_TELEGRAM_BOT_TOKEN` - Telegram bot token (from @BotFather)
- `MAMD_TELEGRAM_CHAT_ID` - Your Telegram chat ID
- `QBT_BASE_URL` - qBittorrent Web UI URL
- `QBT_USERNAME` - qBittorrent username
- `QBT_PASSWORD` - qBittorrent password

See `.env.example` for all available options.

#### 4. Make script executable

```bash
chmod +x run_mam_downloader.sh
```

#### 5. Set up cron job

```bash
crontab -e
```

Add this line to run every hour:

```cron
0 * * * * /opt/automations/mam-downloader/run_mam_downloader.sh >> /opt/automations/mam-downloader/logs/cron.log 2>&1
```

#### 6. Create logs directory

```bash
mkdir -p /opt/automations/mam-downloader/logs
```

---

## How It Works

### Workflow

1. **Monitor Phase**
   - Connects to qBittorrent
   - Counts MAM torrents seeding < threshold days (default: 3 days)
   - If count is below minimum (default: 130):
     - Sends Telegram alert notification
     - Proceeds to download phase

2. **Download Phase**
   - Checks MAM for unsaturated torrent limit
   - Fetches lists of already-snatched torrents (to avoid duplicates)
   - Searches MAM for torrents matching criteria
   - Downloads torrents in batches (max 100 per batch)

3. **Integration Phase**
   - Extracts .torrent files from downloaded batches
   - Adds each torrent to qBittorrent with configured category
   - Sends success notification with count
   - Cleans up temporary files

4. **Optional Features**
   - Sends periodic statistics (upload/download/ratio)
   - Auto-spends bonus points on upload credit

## Configuration

### Key Settings

#### Monitoring Thresholds
```bash
# Alert when new MAM torrents fall below this number
MAMD_MIN_NEW_MAM_SEEDING=130

# Define "new" as seeding less than this many days
MAMD_SEEDING_DAYS_THRESHOLD=3

# Wait this long between alert reminders (seconds)
MAMD_NOTIFY_COOLDOWN_SEC=3600
```

#### qBittorrent Integration
```bash
# Category for auto-downloaded torrents
MAMD_QBT_CATEGORY=mam-auto

# Tracker substring to identify MAM torrents
MAMD_MAM_TRACKER_SUBSTRING=myanonamouse
```

#### Search Criteria
```bash
# Search filter type
MAMD_SEARCH_TYPE=fl-VIP

# Skip these categories (comma-separated)
MAMD_SKIP=sSat,unsat

# Size filters (0 to disable)
MAMD_MIN_SIZE=0
MAMD_MAX_SIZE=0
MAMD_SIZE_UNIT=1048576  # MiB
```

## Telegram Notifications

The script sends three types of notifications:

### 1. Low Seed Count Alert
```
⚠️ MAM new-seed count below target

New MAM torrents (< 3 days): 85
Target new MAM torrents: 130
Total MAM torrents seeding: 450
```

### 2. Auto-Download Success
```
📚 MyAnonaMouse Helper

✅ Auto-download complete

Torrents added to qBittorrent: 45
Category: mam-auto
```

### 3. Statistics Update (Optional)
```
📚 MyAnonaMouse Helper

Uploaded: 2.5 TB
Downloaded: 500 GB
Ratio: 5.00
```

## Troubleshooting

### Check logs

```bash
# View cron execution logs
tail -f /opt/automations/mam-downloader/logs/cron.log

# Test run manually
cd /opt/automations/mam-downloader
./run_mam_downloader.sh
```

### Common issues

**"Invalid MyAnonaMouse session ID"**
- Update `MAMD_MAM_ID` with fresh session cookie from MAM

**"qBittorrent login failed"**
- Verify `QBT_BASE_URL`, `QBT_USERNAME`, `QBT_PASSWORD`
- Ensure qBittorrent Web UI is enabled and accessible

**"No Telegram notifications"**
- Verify `MAMD_TELEGRAM_BOT_TOKEN` and `MAMD_TELEGRAM_CHAT_ID`
- Test with: `curl -X POST "https://api.telegram.org/bot<TOKEN>/sendMessage" -d "chat_id=<CHAT_ID>&text=test"`

## File Structure

```
mam-downloader/
├── main.py                    # Main application logic
├── config.py                  # Configuration loader
├── requirements.txt           # Python dependencies
├── run_mam_downloader.sh      # Cron execution script
├── .env.example               # Example configuration
├── README.md                  # This file
├── storage/                   # Data persistence
│   └── data.json             # State tracking
├── tmp/                       # Temporary files (auto-created, auto-cleaned)
│   ├── batch_*.zip           # Downloaded batch files (deleted after processing)
│   └── extracted_*/          # Extracted .torrent files (deleted after adding to qBittorrent)
└── logs/                      # Log files (create manually)
    └── cron.log              # Cron execution logs
```

### Temporary File Handling

The `tmp/` directory is used for all temporary operations:

1. **Batch Downloads**: MAM batch zip files are downloaded to `tmp/batch_<timestamp>.zip`
2. **Extraction**: Zip contents are extracted to `tmp/extracted_<timestamp>/`
3. **Processing**: .torrent files are read from extracted folders and added to qBittorrent
4. **Cleanup**: After successfully adding torrents to qBittorrent:
   - Zip files are automatically deleted
   - All extracted directories are automatically removed
   - All temporary files are cleaned up
   - `tmp/` directory is emptied and ready for next run

The `tmp/` directory is automatically created on first run and completely cleaned after each execution. No configuration needed - cleanup always happens.

## Security Notes

- Never commit `.env` files to version control
- Store `/opt/automations/mam_downloader.env` with restricted permissions: `chmod 600`
- Regularly rotate your MAM session cookie
- Use a dedicated qBittorrent user account with limited permissions

## Credits

Based on the original [mam-downloader](https://github.com/x1w/mam-downloader) by x1w.

## License

MIT License
