#!/bin/sh

# Exit immediately if a command exits with a non-zero status
set -e

# If Postgres is configured and enabled, wait for it
if [ -n "$POSTGRES_HOST" ] && [ -n "$POSTGRES_PORT" ]; then
  echo "Waiting for PostgreSQL ($POSTGRES_HOST:$POSTGRES_PORT)..."
  while ! nc -z "$POSTGRES_HOST" "$POSTGRES_PORT"; do
    sleep 0.5
  done
  echo "PostgreSQL is ready!"
fi

exec "$@"
