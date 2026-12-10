# SPDX-License-Identifier: GPL-3.0-or-later
"""Standalone Marketplace layout and redistribution guard."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "custom_components/local_ems"

class StandaloneTests(unittest.TestCase):
    def test_only_one_integration_no_ha_apps(self):
        self.assertEqual([p.name for p in (ROOT / "custom_components").iterdir()
                          if p.is_dir() and not p.name.startswith(".")], ["local_ems"])
        self.assertFalse((ROOT / "repository.yaml").exists())
        for name in ("gitea", "gitea_runner", "gitea_mcp", "cloudflared_auth", "vaultwarden"):
            self.assertFalse((ROOT / name).exists(), name)
        self.assertEqual(json.loads((ROOT / "hacs.json").read_text())["name"], "Local EMS")

    def test_preserve_vendor_and_brand_files(self):
        for name in ("brand/icon.png", "brand/icon@2x.png", "brand/logo.png",
                     "frontend/vendor/LICENSE-PFCP",
                     "frontend/vendor/power-flow-card-plus-v0.4.0-beta.1.mjs",
                     "translations/en.json", "translations/de.json"):
            self.assertTrue((COMP / name).is_file(), name)
        self.assertIn("MIT", (COMP / "frontend/vendor/LICENSE-PFCP").read_text())
        self.assertIn("GNU GENERAL PUBLIC LICENSE", (ROOT / "LICENSE").read_text())
        self.assertIn("d9f3a9255776b3e1a270bf72b2c8039e22047104",
                      (ROOT / "THIRD_PARTY_NOTICES.md").read_text())

    def test_standalone_manifest_identity(self):
        manifest = json.loads((COMP / "manifest.json").read_text())
        self.assertEqual(manifest["domain"], "local_ems")
        self.assertEqual(manifest["documentation"], "https://github.com/riederch/local-ems/blob/main/docs/local-ems.md")
        self.assertEqual(manifest["issue_tracker"], "https://github.com/riederch/local-ems/issues")

if __name__ == "__main__":
    unittest.main()
