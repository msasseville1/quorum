#!/bin/bash
# Restore PostgreSQL backup
# Usage: ./scripts/restore.sh backups/scholarfeed-20240101_030000.sql.gz

BACKUP_FILE=$1
if [ -z "$BACKUP_FILE" ]; then
    echo "Usage: $0 <backup-file.sql.gz>"
    exit 1
fi

echo "WARNING: This will replace the current database!"
read -p "Are you sure? (y/N) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    exit 0
fi

gunzip -c "$BACKUP_FILE" | docker compose exec -T postgres psql -U scholar scholarfeed

echo "Restore complete."
