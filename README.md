# talos-upgrade-notification

A minimal container that checks whether your Talos Linux nodes are running the latest release and sends a [Pushover](https://pushover.net/) notification when an upgrade is available.

Designed to run as a Kubernetes `CronJob` but also works standalone via Docker.

## How it works

1. `talosctl version` is executed against the configured node and its current version tag is extracted.
2. The latest Talos release tag is fetched by looking at latest release on GitHub.
3. If the versions differ a Pushover notification is sent.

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
