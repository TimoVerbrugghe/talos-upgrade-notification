# talos-upgrade-notification

A minimal container that checks whether your Talos Linux nodes are running the latest release and sends a [Pushover](https://pushover.net/) notification when an upgrade is available.

Designed to run as a Kubernetes `CronJob` but also works standalone via Docker.

## How it works

1. `talosctl version` is executed against the configured node and only its **Server** version tag is extracted, never the local client version.
2. GitHub's latest release endpoint supplies the target; draft/prerelease responses and invalid stable version tags are rejected.
3. A Pushover notification is sent only when the target is semantically newer than the server version. Equal or older targets do not notify. A stable release is newer than a prerelease of the same version; build metadata does not affect ordering.

Failed queries, malformed API responses, and missing/invalid version data terminate with an error without sending a notification. The notification title includes current and target versions, and its message includes the official installer image and release link. Image Factory/custom installations must use their matching installer image instead.

## Tests

Run the isolated entrypoint tests with Python 3 and `jq` installed:

```sh
python3 -m unittest discover -s tests -v
```

Tests mock `talosctl` and `curl`; they do not query nodes or send real notifications.

## Prerequisites

- A Talos node reachable by hostname or IP.
- A valid `talosconfig` with read access to the target node.
- A [Pushover](https://pushover.net/) application token and user key.

## Configuration

| Environment variable  | Description                              | Default                    |
|-----------------------|------------------------------------------|----------------------------|
| `TALOS_NODE`          | Hostname / IP of the Talos node to query | ``                         |
| `TALOS_ENDPOINT`      | Talos API endpoint (usually same as node)| ``                         |
| `PUSHOVER_USER_KEY`   | Pushover user/group key                  | *(required)*               |
| `PUSHOVER_API_TOKEN`  | Pushover application API token           | *(required)*               |


## Deploying in Talos Cluster

A self-contained example is provided in `examples/`. It uses a single container and manages secrets via Kustomize secret generators.

1. Fill in `pushover.env` (use `upgrade-notification/pushover.env.template` as a starting point):

   ```dotenv
   api_token=your_api_token_here
   user_key=your_user_key_here
   ```

2. Place your `talosconfig` next to `kustomization.yaml`.

3. Apply with Kustomize:

   ```bash
   kubectl apply -k examples/
   ```
