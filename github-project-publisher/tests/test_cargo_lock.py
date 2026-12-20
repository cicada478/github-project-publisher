import unittest

from test_preflight import preflight


class CargoLockTests(unittest.TestCase):
    def scan(self, path="Cargo.lock", prefix="", trailer="", field="checksum", version=4, digits=None):
        digits = digits or "a" * 20 + "4111" + "1" * 12 + "b" * 28
        lines = [f"version = {version}", "[[package]]", 'name = "demo"', 'version = "1.0.0"',
                 'source = "registry+https://example.org/index"', f'{field} = "{digits}"{trailer}']
        findings = []
        preflight.scan_text_lines(lines, path, ".lock", findings, prefix)
        return [f.code for f in findings if f.code.endswith(("payment-card-number", "personal-id-number"))]

    def test_generated_checksum(self):
        for scope in ("", "history-", "staged-"):
            path = (scope[:-1] + ":abcdef:" if scope else "") + "launcher/Cargo.lock"
            self.assertFalse(self.scan(path, scope))

    def test_other_data_stays_protected(self):
        self.assertTrue(self.scan("other.lock"))
        self.assertTrue(self.scan(field="other"))
        self.assertTrue(self.scan(trailer=" # comment"))
        self.assertTrue(self.scan(version=0))
        self.assertTrue(self.scan(trailer=" invalid"))

    def test_identity_pattern_and_versions(self):
        synthetic = "a" * 23 + "0" * 17 + "1" + "b" * 23
        for version in (3, 4):
            self.assertFalse(self.scan(version=version, digits=synthetic))
        self.assertIn("personal-id-number", self.scan("other.lock", digits=synthetic))
        self.assertTrue(self.scan(digits=synthetic[:-1]))
        self.assertTrue(self.scan(digits=synthetic + "b"))

    def test_other_lines_in_same_file_still_scanned(self):
        trailer = '\ndependencies = [\n "demo ' + "4111" + "1" * 12 + '",\n]'
        self.assertEqual(self.scan(trailer=trailer), ["payment-card-number"])
