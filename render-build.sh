#!/usr/bin/env bash
# exit on error
set -o errexit

# Install dependencies
pip install -r requirements.txt

# Build frontend
echo "Building frontend..."
cd frontend
npm install
npm run build
cd ..

# Create static directory if it doesn't exist
mkdir -p staticfiles

# Collect static files
python manage.py collectstatic --no-input

# Run migrations (Force creation if missing)
python manage.py makemigrations streaming
python manage.py migrate --no-input

# Create superuser if it doesn't exist
python create_admin.py

# Fix database sequence desync (Fixes 500 error on Review creation)
python manage.py fix_review_sequence

# Fix database sequence desync (Fixes 500 error on Watch Party creation)
python manage.py fix_room_sequence
