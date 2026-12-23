import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parent.parent

class ActionTests(unittest.TestCase):
    def run_action(self, manifest, workspace=ROOT):
        env=os.environ.copy()
        env.update(GITHUB_WORKSPACE=str(workspace),GITHUB_ACTION_PATH=str(ROOT),GHOST_MANIFEST=str(manifest))
        return subprocess.run(["bash",str(ROOT/"run-action.sh")],env=env,capture_output=True,text=True)
    def test_success_fixture(self):
        r=self.run_action("fixtures/supported.json")
        self.assertEqual(r.returncode,0);self.assertIn('"verdict": "SUPPORTED"',r.stdout)
    def test_failure_fixture(self):
        r=self.run_action("fixtures/example.json")
        self.assertEqual(r.returncode,1);self.assertIn("PREMATURE_SUCCESS",r.stdout)
    def test_outside(self):
        self.assertEqual(self.run_action("/etc/passwd").returncode,2)
    def test_missing(self):
        self.assertEqual(self.run_action("fixtures/nope.json").returncode,2)
    def test_symlink_outside(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture.json"
            p.symlink_to(ROOT/"fixtures/supported.json")
            self.assertEqual(self.run_action(p.name,d).returncode,2)
    def test_shell_literal(self):
        self.assertEqual(self.run_action('$(touch forbidden)').returncode,2)
        self.assertFalse((ROOT/"forbidden").exists())
