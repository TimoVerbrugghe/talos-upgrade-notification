#!/bin/sh
set -e

fail() {
  echo "Error: $*" >&2
  exit 1
}

echo "Querying Talos version on node: $TALOS_NODE"

# Get current Talos version from the node
if ! VERSION_OUTPUT=$(talosctl version \
  --nodes "$TALOS_NODE" \
  --endpoints "$TALOS_ENDPOINT" \
  --talosconfig /talosconfig/talosconfig \
  --short); then
  fail "Failed to query Talos server version."
fi

if ! CURRENT_TAG=$(printf '%s\n' "$VERSION_OUTPUT" | awk '
  /^Server:/ { server = 1; next }
  /^Client:/ { server = 0; next }
  server && $1 == "Tag:" {
    count++
    tag = $2
    if (NF != 2) invalid = 1
  }
  END {
    if (count != 1 || invalid) exit 1
    print tag
  }
'); then
  fail "Expected exactly one Talos server version tag."
fi

# Get latest Talos release tag from GitHub
if ! RELEASE_JSON=$(curl -fsS https://api.github.com/repos/siderolabs/talos/releases/latest); then
  fail "Failed to fetch the latest Talos release from GitHub."
fi

if ! LATEST_TAG=$(printf '%s\n' "$RELEASE_JSON" | jq -ers '
  if length == 1 and (.[0] | type) == "object" then .[0]
  else error("Expected one release object") end
  | if .draft == false and .prerelease == false
       and (.tag_name | type) == "string"
       and (.tag_name | test("^v(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\z"))
    then .tag_name
    else error("Expected a valid stable Talos release tag") end
'); then
  fail "Invalid or missing stable release data from GitHub."
fi

if ! UPGRADE_AVAILABLE=$(jq -nr --arg current "$CURRENT_TAG" --arg target "$LATEST_TAG" '
  def version:
    if test("^v?(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)(-[0-9A-Za-z-]+(\\.[0-9A-Za-z-]+)*)?(\\+[0-9A-Za-z-]+(\\.[0-9A-Za-z-]+)*)?\\z")
    then capture("^v?(?<major>[0-9]+)\\.(?<minor>[0-9]+)\\.(?<patch>[0-9]+)(-(?<pre>[0-9A-Za-z.-]+))?")
    else error("Invalid Talos server semantic version") end
    | if (.pre // "" | split(".") | any(.[]; test("^0[0-9]+$")))
      then error("Invalid numeric prerelease identifier") else . end
    | {core: ([.major, .minor, .patch] | map(tonumber)), pre: (.pre // "")};
  ($current | version) as $current_version
  | ($target | version) as $target_version
  | $target_version.core > $current_version.core
    or ($target_version.core == $current_version.core and $current_version.pre != "")
'); then
  fail "Invalid Talos server version: $CURRENT_TAG"
fi

echo "Current Talos version: $CURRENT_TAG"
echo "Latest Talos version:  $LATEST_TAG"

# Send Pushover notification if an upgrade is available
if [ "$UPGRADE_AVAILABLE" = "true" ]; then
  echo "Upgrade available – sending Pushover notification..."
  curl -sf \
    --form-string "token=$PUSHOVER_API_TOKEN" \
    --form-string "user=$PUSHOVER_USER_KEY" \
    --form-string "title=Talos upgrade available: $CURRENT_TAG → $LATEST_TAG" \
    --form-string "message=Upgrade image: ghcr.io/siderolabs/installer:$LATEST_TAG. Release: https://github.com/siderolabs/talos/releases/tag/$LATEST_TAG. For Image Factory/custom installations, use your matching installer image with this version." \
    https://api.pushover.net/1/messages.json
  echo "Notification sent."
else
  echo "No newer stable Talos release available (current: $CURRENT_TAG, latest: $LATEST_TAG)."
fi
