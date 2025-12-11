#!/bin/bash
# MAM Downloader - Automated torrent monitoring and download script
# Run this script via cron to automatically maintain your seeding ratio
#
# Example cron entry (runs every hour):
# 0 * * * * /opt/automations/mam-downloader/run_mam_downloader.sh >> /opt/automations/mam-downloader/logs/cron.log 2>&1

# Set working directory
cd "$(dirname "$0")"

# Load environment variables
set -a
source /opt/automations/mam_downloader.env
set +a

# Run the script
exec /usr/bin/python3 /opt/automations/mam-downloader/main.py
