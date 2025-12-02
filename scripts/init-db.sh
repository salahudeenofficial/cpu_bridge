#!/bin/bash
set -e

echo "Initializing database..."

# Database is already created by POSTGRES_DB env var
# Just verify connection
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    SELECT 'Database initialized successfully' AS status;
EOSQL

echo "Database initialization complete"




