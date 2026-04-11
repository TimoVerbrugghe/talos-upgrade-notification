#!/bin/sh
set -e

TALOS_VERSION_FILE=/tmp/talos_version.txt

echo "Querying Talos version on node: $TALOS_NODE"

# Get current Talos version from the node
talosctl version \
  --nodes "$TALOS_NODE" \
  --endpoints "$TALOS_ENDPOINT" \
  --talosconfig /talosconfig/talosconfig \
  --short > "$TALOS_VERSION_FILE"

CURRENT_TAG=$(grep 'Tag:' "$TALOS_VERSION_FILE" | awk '{print $2}')

# Get latest Talos release tag from GitHub
LATEST_TAG=$(curl -sf https://api.github.com/repos/siderolabs/talos/releases/latest \
  | grep '"tag_name":' \
  | head -n 1 \
  | awk -F '"' '{print $4}')

echo "Current Talos version: $CURRENT_TAG"
echo "Latest Talos version:  $LATEST_TAG"

# Send Pushover notification if an upgrade is available
if [ "$CURRENT_TAG" != "$LATEST_TAG" ]; then
  echo "Upgrade available – sending Pushover notification..."
  curl -sf \
    --form-string "token=$PUSHOVER_API_TOKEN" \
    --form-string "user=$PUSHOVER_USER_KEY" \
    --form-string "title=Talos upgrade available: $CURRENT_TAG → $LATEST_TAG" \
    --form-string "message=You can perform the upgrade using 't upgrade -n <node-name> --image <imagecode>:$LATEST_TAG'. You can also upgrade Kubernetes by running 't upgrade-k8s'." \
    https://api.pushover.net/1/messages.json
  echo "Notification sent."
else
  echo "Talos is up to date ($CURRENT_TAG)."
fi
