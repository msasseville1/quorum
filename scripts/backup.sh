#!/bin/bash
# PostgreSQL backup script for ScholarFeed
# Run via cron: 0 3 * * * /path/to/backup.sh

BACKUP_DIR="$(dirname "$0")/../backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
RETENTION_DAYS=30

mkdir -p "$BACKUP_DIR"

# Dump database
docker compose exec -T postgres pg_dump -U scholar scholarfeed | gzip > "$BACKUP_DIR/scholarfeed-$TIMESTAMP.sql.gz"

if [ $? -eq 0 ]; then
    echo "Backup created: scholarfeed-$TIMESTAMP.sql.gz"
else
    echo "ERROR: Backup failed!"
    exit 1
fi

# Clean old backups
find "$BACKUP_DIR" -name "scholarfeed-*.sql.gz" -mtime +$RETENTION_DAYS -delete

echo "Cleanup complete. Backups older than $RETENTION_DAYS days removed."
