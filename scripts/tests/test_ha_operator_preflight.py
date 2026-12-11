import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "ha-operator-preflight.sh"
MOCK_HA = r'''#!/usr/bin/env python3
import json, os, sys
mode = os.environ.get("FIXTURE_MODE", "normal")
args = sys.argv[1:]
if mode == "legacy" and args[0] == "apps":
    sys.exit(1)
if args[0] in ("apps", "addons") and args[1] != "info":
    if mode == "list_error":
        print("TOPSECRET")
        sys.exit(1)
    data = {"addons": [
        {"slug":"abc123_gitea", "installed":True, "version":"1.27.2", "version_latest":"28.4.0", "other":"TOPSECRET"},
        {"slug":"abc123_cloudflared_auth", "installed":True, "version":"7.0.23-rch1", "version_latest":"7.0.23-rch2"},
        {"slug":"abc123_gitea_runner", "installed":True, "version":"5.4.1-rch2", "version_latest":"6.2.0-rch1"},
        {"slug":"abc123_vaultwarden", "installed":False, "version":None},
        {"slug":"core_ssh", "version":"1.2.3"}]}
elif args[:2] == ["core", "info"]:
    data = {"version":"2026.12.1", "ssl":False, "ip_address":"PRIVATEIP"}
elif args[0] in ("apps", "addons") and args[1] == "info":
    if mode == "info_error":
        print("TOPSECRET")
        sys.exit(1)
    data = {"options": {"tunnel_token":"TOPSECRET", "external_hostname":"PRIVATEHOST", "ha_origin_tls_skip_verify":False,
        "catch_all_service":"https://PRIVATEHOST/PATHSECRET", "catch_all_origin_tls_ca":"PRIVATECA.pem",
        "additional_hosts":[{"service":"https://user:PASSSECRET@PRIVATEHOST/PATHSECRET", "bearer_token":"TOPSECRET", "origin_tls_server_name":"PRIVATEHOST"},
                            {"service":"http://PRIVATEHOST", "basic_auth_username":"PRIVATEUSER", "basic_auth_password":"PASSSECRET"},
                            {"service":"tcp://PRIVATEHOST"}]}}
    if mode == "malformed":
        data["options"]["additional_hosts"] = [None]
    elif mode == "local":
        data["options"].pop("tunnel_token")
    elif mode == "redacted":
        # Supervisor info_data() intentionally returns {} to unprivileged callers.
        data["options"] = {}
    elif mode == "defaults":
        data["options"] = {"external_hostname":"", "additional_hosts":[]}
    elif mode == "invalid_token":
        data["options"]["tunnel_token"] = True
    elif mode == "missing_options":
        data.pop("options")
else:
    sys.exit(1)
print(json.dumps({"result":"ok", "data":data}))
'''


@unittest.skipUnless(shutil.which("jq"), "jq required")
class OperatorPreflightTest(unittest.TestCase):
    def run_fixture(self, mode):
        with tempfile.TemporaryDirectory() as tmp:
            mock = Path(tmp) / "ha"
            mock.write_text(MOCK_HA)
            mock.chmod(0o755)
            env = dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"], FIXTURE_MODE=mode)
            result = subprocess.run(["sh", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=15)
            for secret in ("TOPSECRET", "PRIVATE", "PASSSECRET", "PATHSECRET"):
                self.assertNotIn(secret, result.stdout + result.stderr)
            return result

    def test_inventory_and_redaction(self):
        for mode in ("normal", "legacy", "local"):
            with self.subTest(mode=mode):
                result = self.run_fixture(mode)
                self.assertEqual(result.returncode, 0, result.stderr)
                data = json.loads(result.stdout)
                self.assertEqual(data["core"]["version"], "2026.12.1")
                self.assertEqual(len(data["apps"]), 3)
                cloud = data["cloudflared"][0]
                self.assertEqual(cloud["mode"], "local" if mode == "local" else "remote")
                self.assertIs(cloud["ha_tls"]["skip_verify"], False)
                self.assertEqual([x["auth"] for x in cloud["additional_hosts"]], ["bearer", "basic", "none"])
                self.assertEqual([x["scheme"] for x in cloud["additional_hosts"]], ["https", "http", "other"])

    def test_unavailable_details(self):
        for mode in ("malformed", "info_error", "redacted", "invalid_token", "missing_options"):
            with self.subTest(mode=mode):
                result = self.run_fixture(mode)
                self.assertEqual(result.returncode, 0, result.stderr)
                data = json.loads(result.stdout)
                self.assertEqual(len(data["apps"]), 3)
                cloud = data["cloudflared"][0]
                self.assertEqual(cloud["status"], "unavailable")
                self.assertNotIn("mode", cloud)
                self.assertNotIn("additional_hosts", cloud)

    def test_visible_default_options(self):
        result = self.run_fixture("defaults")
        self.assertEqual(result.returncode, 0, result.stderr)
        cloud = json.loads(result.stdout)["cloudflared"][0]
        self.assertEqual(cloud["status"], "ok")
        self.assertEqual(cloud["mode"], "local")
        self.assertFalse(cloud["ha_route_configured"])
        self.assertEqual(cloud["additional_hosts"], [])

    def test_list_failure(self):
        result = self.run_fixture("list_error")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
