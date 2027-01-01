"""The installer, the updates and the guides have to name the same repository, or a board installs one project and updates to another."""
import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class WhereVersionsComeFrom(unittest.TestCase):
    def test_everything_names_the_same_repository(self):
        source = tomllib.loads((ROOT / "config.example.toml").read_text())["updates"]["from"]
        for name in ("install.sh", "README.md", "BUILD.md"):
            found = re.findall(r"https://github\.com/[\w.-]+/[\w.-]+/releases/latest(?:/download)?", (ROOT / name).read_text())
            self.assertTrue(found, name)
            self.assertEqual({f.removesuffix("/download") for f in found}, {source.removesuffix("/download")}, name)


if __name__ == "__main__":
    unittest.main()
