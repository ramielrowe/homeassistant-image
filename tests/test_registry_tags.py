"""Verify publication safety without credentials or a live registry."""
import io
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import json

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/registry-tags.py"
SHA = "a" * 40


def version(digest, *tags):
    return {"name": digest, "metadata": {"container": {"tags": list(tags)}}}


class RegistryTagsTest(unittest.TestCase):
    def check(self, responses, ref="main"):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            env = {"REPOSITORY": "Example/HA", "OWNER_TYPE": "User",
                   "GITHUB_SHA": SHA, "REF_NAME": ref,
                   "REF_TYPE": "branch" if ref == "main" else "tag",
                   "GH_TOKEN": "test-token", "GITHUB_OUTPUT": str(output)}
            with patch.dict(os.environ, env), patch("urllib.request.urlopen", side_effect=responses):
                runpy.run_path(str(SCRIPT))
            return output.read_text()

    def test_first_publication(self):
        self.assertEqual(self.check([HTTPError("test", 404, "missing", {}, None)]), "exists=false\n")

    def test_existing_commit_is_reused(self):
        response = io.BytesIO(json.dumps([version("sha256:one", "sha-" + SHA)]).encode())
        self.assertEqual(self.check([response]), "exists=true\n")

    def test_version_cannot_move(self):
        response = io.BytesIO(json.dumps([version("sha256:old", "v1.0.0")]).encode())
        with self.assertRaisesRegex(RuntimeError, "overwrite"):
            self.check([response], "v1.0.0")

    def test_authentication_error_fails_closed(self):
        with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
            self.check([HTTPError("test", 403, "denied", {}, None)])

    def test_pagination_finds_older_commit(self):
        page1 = [version("sha256:other" + str(i)) for i in range(100)]
        page2 = [version("sha256:one", "sha-" + SHA, "v1.0.0")]
        responses = [io.BytesIO(json.dumps(page).encode()) for page in (page1, page2)]
        self.assertEqual(self.check(responses, "v1.0.0"), "exists=true\n")


if __name__ == "__main__":
    unittest.main()
