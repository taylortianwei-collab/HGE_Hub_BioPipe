#!/bin/sh
set -e

# Wait for PostgreSQL to be ready
echo "Waiting for PostgreSQL..."
while true; do
  python -c "
import socket
import os
host = os.environ.get('POSTGRES_HOST', 'db')
port = int(os.environ.get('POSTGRES_PORT', 5432))
try:
    s = socket.socket()
    s.settimeout(2)
    s.connect((host, port))
    s.close()
except Exception:
    import sys
    sys.exit(1)
" && break
  sleep 1
done
echo "PostgreSQL is ready."

# Run migrations
echo "Running migrations..."
python manage.py migrate --noinput

# Create superuser (idempotent)
echo "Creating superuser..."
python manage.py create_superuser

# Collect static files
echo "Collecting static files..."
python manage.py collectstatic --noinput

# Start gunicorn
echo "Starting gunicorn..."
exec gunicorn biopipe.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers ${GUNICORN_WORKERS:-4} \
    --timeout ${GUNICORN_TIMEOUT:-120} \
    --access-logfile - \
    --error-logfile -
