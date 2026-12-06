import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ENTRYPOINT = Path(__file__).resolve().parents[1] / "app" / "entrypoint.sh"


class EntrypointTests(unittest.TestCase):
    def run_entrypoint(self, current="v1.14.7", target="v1.14.7", *,
                       client="v1.13.5", output=None, release=None,
                       api_status=0, talos_status=0):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "version").write_text(
                output if output is not None else
                f"Client:\nTalos {client}\nServer:\n"
                f"\tNODE:        192.0.2.1\n\tTag:         {current}\n"
                "\tSHA:         abcdef123456\n\tBuilt:       \n"
                "\tGo version:  go1.25.0\n\tOS/Arch:     linux/amd64\n"
                "\tEnabled:     RBAC\n"
            )
            (root / "release").write_text(
                release if release is not None else
                json.dumps({"tag_name": target, "draft": False, "prerelease": False})
            )
            scripts = {
                "talosctl": '#!/bin/sh\ncat "$FIXTURES/version"\nexit "$TALOS_STATUS"\n',
                "curl": """#!/bin/sh
for arg do
  case "$arg" in
    https://api.github.com/repos/siderolabs/talos/releases/latest)
      cat "$FIXTURES/release"
      exit "$API_STATUS"
      ;;
    https://api.pushover.net/1/messages.json)
      printf '%s\\n' "$@" > "$FIXTURES/notification"
      exit 0
      ;;
  esac
done
echo "Unexpected curl request" >&2
exit 1
""",
            }
            for name, script in scripts.items():
                binary = root / name
                binary.write_text(script)
                binary.chmod(0o755)
            result = subprocess.run(
                ["sh", str(ENTRYPOINT)], capture_output=True, text=True,
                env={**os.environ, "PATH": f"{root}:{os.environ['PATH']}",
                     "FIXTURES": str(root), "API_STATUS": str(api_status),
                     "TALOS_STATUS": str(talos_status), "TALOS_NODE": "192.0.2.1",
                     "TALOS_ENDPOINT": "192.0.2.1", "PUSHOVER_API_TOKEN": "test-token",
                     "PUSHOVER_USER_KEY": "test-user"},
            )
            notification = root / "notification"
            return result, notification.read_text() if notification.exists() else ""

    def test_server_not_client_determines_upgrade(self):
        for client, current, expected in [
            ("v1.13.0", "v1.14.7", False),
            ("v1.14.7", "v1.13.0", True),
            ("v1.15.0", "v1.14.7", False),
        ]:
            for two_tag in (False, True):
                with self.subTest(client=client, current=current, two_tag=two_tag):
                    output = (
                        f"Client:\n\tTag: {client}\nServer:\n"
                        f"\tNODE: 192.0.2.1\n\tTag: {current}\n"
                    ) if two_tag else None
                    result, notification = self.run_entrypoint(
                        current, client=client, output=output
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(f"Current Talos version: {current}", result.stdout)
                    self.assertEqual(bool(notification), expected)

    def test_semantic_upgrade_ordering(self):
        for current, target, expected in [
            ("v1.14.7", "v1.14.7", False),
            ("v1.14.7", "v1.14.8", True),
            ("v1.14.7", "v1.14.6", False),
            ("v1.14.9", "v1.14.10", True),
            ("v1.14.10", "v1.14.9", False),
            ("v1.9.9", "v1.10.0", True),
            ("v1.15.0", "v1.14.7", False),
            ("v1.99.0", "v2.0.0", True),
            ("v2.0.0", "v1.99.0", False),
            ("v1.14.7-rc.1", "v1.14.7", True),
            ("v1.15.0-alpha.1", "v1.14.7", False),
            ("v1.14.7+custom.1", "v1.14.7", False),
            ("1.14.7", "v1.14.7", False),
        ]:
            with self.subTest(current=current, target=target):
                result, notification = self.run_entrypoint(current, target)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(bool(notification), expected)

    def test_notification_has_versions_and_usable_references(self):
        result, notification = self.run_entrypoint("v1.14.6")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("title=Talos upgrade available: v1.14.6 \u2192 v1.14.7", notification)
        self.assertIn("ghcr.io/siderolabs/installer:v1.14.7", notification)
        self.assertIn("https://github.com/siderolabs/talos/releases/tag/v1.14.7", notification)

    def test_bad_api_data_fails_without_notification(self):
        for release in [
            "", "not json", "null", "[]", "{}", '{"message":"rate limited"}',
            '{"tag_name":null,"draft":false,"prerelease":false}',
            '{"tag_name":"v1.14.8"}',
            '{"tag_name":"v1.14.8","draft":true,"prerelease":false}',
            '{"tag_name":"v1.14.8","draft":false,"prerelease":true}',
            '{"tag_name":"v1.14.8-rc.1","draft":false,"prerelease":false}',
            '{"tag_name":"v1.014.8","draft":false,"prerelease":false}',
            '{"tag_name":"v1.14.8\\n","draft":false,"prerelease":false}',
            '{"tag_name":"garbage","draft":false,"prerelease":false}',
            '{"tag_name":12,"draft":false,"prerelease":false}',
            '{"tag_name":"v1.14.8","draft":false,"prerelease":false}\n{}',
        ]:
            with self.subTest(release=release):
                result, notification = self.run_entrypoint(release=release)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("stable release data", result.stderr)
                self.assertFalse(notification)

    def test_failed_queries_fail_even_with_valid_output(self):
        for options, error in [
            ({"api_status": 22}, "Failed to fetch"),
            ({"talos_status": 1}, "Failed to query"),
        ]:
            with self.subTest(options=options):
                result, notification = self.run_entrypoint("v1.14.6", **options)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(error, result.stderr)
                self.assertFalse(notification)

    def test_missing_or_ambiguous_server_tag_fails(self):
        for output in [
            "", "Client:\n\tTag: v1.14.6\n",
            "Client:\n\tTag: v1.14.6\nServer:\n\tNODE: 192.0.2.1\n",
            "Server:\n\tTag:\n",
            "Server:\n\tTag: v1.14.6 extra\n",
            "Server:\n\tTag: v1.14.6\n\tTag: v1.14.7\n",
        ]:
            with self.subTest(output=output):
                result, notification = self.run_entrypoint(output=output)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("server version", result.stderr)
                self.assertFalse(notification)

    def test_invalid_server_version_fails(self):
        for current in ["garbage", "v1.14", "v01.14.6", "v1.14.6-rc.01", "v1.14.6-"]:
            with self.subTest(current=current):
                result, notification = self.run_entrypoint(current)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Invalid Talos server version", result.stderr)
                self.assertFalse(notification)


if __name__ == "__main__":
    unittest.main()
