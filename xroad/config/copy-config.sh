#!/bin/bash
# Adapted from the X-Road 7 workshop (MIT, NIIS). Copies the configuration files from
# /workshop/config (when mounted) to /etc/xroad/conf.d on first start, then runs the
# image's own entrypoint. The test CA uses it only for the IPv4 fallback below.
#
# Added for Absaroka: on a host without IPv6 (some container sandboxes), nginx cannot
# listen on [::] and the test images' Java debug agents cannot bind to "*". Point both
# at IPv4. This changes configuration only, never X-Road code, and does nothing on a
# host with IPv6.
set -euo pipefail

SRC=/workshop/config
DEST=/etc/xroad/conf.d
MARKER=$DEST/.workshop-config-copied

if [ -d "$SRC" ] && [ ! -f "$MARKER" ]; then
  mkdir -p "$DEST"
  for f in local.ini mail.yml acme.yml; do
    [ -f "$SRC/$f" ] || continue
    install -o xroad -g xroad -m 640 "$SRC/$f" "$DEST/$f"
    echo "$(date --utc -Iseconds) INFO [copy-config] Copied $f to $DEST"
  done
  touch "$MARKER"
fi

if [ ! -e /proc/net/if_inet6 ]; then
  echo "$(date --utc -Iseconds) INFO [copy-config] No IPv6 on this host: using IPv4 listeners"
  for f in /etc/nginx/sites-available/* /etc/xroad/nginx/*.conf /etc/nginx/conf.d/*.conf; do
    [ -f "$f" ] && sed -i '/listen \[::\]/d' "$f"
  done
  [ -f /etc/xroad/services/local.conf ] && sed -i 's/address=\*:/address=0.0.0.0:/g' /etc/xroad/services/local.conf
fi

exec "$@"
