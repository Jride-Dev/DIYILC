import unittest
from unittest.mock import patch
import release_beta as promotion


class PromotionTests(unittest.TestCase):
    def setUp(self):
        self.smoke = dict(success=True, build=dict(build_version_matches=True,
            application_version="v", source_commit="sha"), accepted_assets_hash_verified=46,
            ocr=dict(available=True), recognition88a=dict(save_reload=True),
            assembly=dict(steps=10), output_networks=dict(inspection_steps=7, project_unchanged=True))
        self.app = dict(regression_tests=dict(tests=671, errors=0, failures=0, skipped=0),
                        git_commit="sha", application_version="v", source_changes=[], smoke=self.smoke)
        self.qa = dict(success=True, bootstrap_only=False, expected_version="v", installer="hash",
            tests=[dict(scenario=s, installed_smoke=self.smoke) for s in (
                "fresh","reinstalled","upgraded","reinstall","previous-version",
                "upgrade","downgrade-blocked","upgrade-final")])

    def validate(self):
        promotion.validate_reports(self.app,self.qa,self.smoke,"v","sha","hash")

    def test_complete(self):
        self.validate()

    def test_failed_or_skipped(self):
        for field in ("errors","failures","skipped"):
            self.app["regression_tests"][field] = 1
            self.assertRaises(ValueError,self.validate)
            self.app["regression_tests"][field] = 0

    def test_source_version_and_assets(self):
        for row,key,value in [(self.smoke["build"],"source_commit","other"),
                              (self.qa,"expected_version","old"),(self.qa,"installer","other"),
                              (self.smoke,"accepted_assets_hash_verified",45),
                              (self.smoke["ocr"],"available",False)]:
            old = row[key]
            row[key] = value
            self.assertRaises(ValueError,self.validate)
            row[key] = old

    def test_upgrade_required(self):
        self.qa["tests"].pop()
        self.assertRaises(ValueError,self.validate)

    @patch("release_beta.subprocess.run")
    @patch("release_beta.output",return_value="existing")
    def test_existing_release_protected(self, output, run):
        self.assertRaises(ValueError,promotion.publish,"v1","sha",[],None)
        run.assert_not_called()
