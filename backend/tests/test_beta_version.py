import json
from pathlib import Path
import unittest

from backend.version import APP_VERSION


class BetaVersionTests(unittest.TestCase):
    def test_backend_and_frontend_versions_match_the_release_tag(self):
        repo_root = Path(__file__).parents[2]
        package_version = json.loads((repo_root / "frontend" / "package.json").read_text())["version"]
        self.assertEqual(APP_VERSION, "1.1.0-beta.3")
        self.assertEqual(package_version, APP_VERSION)


if __name__ == "__main__":
    unittest.main()
