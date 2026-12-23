import unittest
from unittest.mock import patch
import release_sync as audit


class ReleaseSyncTests(unittest.TestCase):
    def test_stacked_merge_missing_from_main(self):
        pr = dict(number=12, head=dict(ref="codex/phase9.5"), title="Guide",
                  base=dict(ref="old-parent"), merged_at="today", merge_commit_sha="a")
        with patch.object(audit, "api", return_value=[pr]), patch.object(audit, "in_main", return_value=False):
            with self.assertRaisesRegex(ValueError, "old-parent"):
                audit.check_phases()
            pr["merged_at"] = None
            audit.check_phases()

    def test_wrong_build(self):
        run = dict(path=".github/workflows/windows-release.yml", event="push", head_branch="main",
                   head_repository=dict(full_name=audit.REPO), head_sha="a", conclusion="success")
        audit.check_run(run, "a")
        for key, wrong in (("head_sha", "b"), ("head_branch", "topic"), ("conclusion", "failure"),
                           ("event", "pull_request"), ("path", ".github/workflows/website.yml")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit.check_run({**run, key: wrong}, "a")
