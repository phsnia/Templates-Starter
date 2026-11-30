#!/usr/bin/env bash
# Optional, MySQL only: creates the dev and test databases with the local `mysql` CLI.
set -euo pipefail

MYSQL_USER="${MYSQL_USER:-root}"
mysql -u "$MYSQL_USER" -p -e "CREATE DATABASE IF NOT EXISTS app_db; CREATE DATABASE IF NOT EXISTS app_db_test;"
echo "Created app_db and app_db_test"
