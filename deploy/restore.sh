#!/bin/sh
# Chạy trên máy chủ: ./restore.sh <file.dump> <file.filestore.tar.gz>
set -eu
docker compose up -d db
sleep 10
docker compose exec -T db createdb -U odoo is336
docker compose cp "$1" db:/tmp/restore.dump
docker compose exec -T db pg_restore -U odoo --no-owner --no-privileges -d is336 /tmp/restore.dump
docker compose run --rm -T --user root -v "$(realpath "$2"):/tmp/fs.tar.gz:ro" odoo \
  sh -c 'mkdir -p /var/lib/odoo/filestore && tar -xzf /tmp/fs.tar.gz -C /var/lib/odoo/filestore && chown -R odoo:odoo /var/lib/odoo'
docker compose up -d
