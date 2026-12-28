import tempfile
import unittest
from pathlib import Path

from tools.check_packaging_paths import inspect


class PackagingPathContractTests(unittest.TestCase):
    builder = 'cp "$LLAMA_PREFIX/bin/llama-server" "$RES/llama/bin/llama-server"'
    matching_engine = 'let bundled = resourceURL("llama/bin/llama-server")'

    def test_source_only_does_not_claim_bundle_was_checked(self):
        report = inspect(self.builder, self.matching_engine)
        self.assertTrue(report["ok"])
        self.assertFalse(report["resources_checked"])
        self.assertIsNone(report["builder_file_exists"])

    def test_explicit_bundle_missing_server_fails(self):
        with tempfile.TemporaryDirectory() as d:
            report = inspect(self.builder, self.matching_engine, Path(d))
        self.assertFalse(report["ok"])
        self.assertFalse(report["builder_file_exists"])

    def test_explicit_bundle_non_executable_server_fails(self):
        with tempfile.TemporaryDirectory() as d:
            resource = Path(d)
            server = resource / "llama/bin/llama-server"
            server.parent.mkdir(parents=True)
            server.write_text("synthetic fixture")
            server.chmod(0o600)
            report = inspect(self.builder, self.matching_engine, resource)
        self.assertFalse(report["ok"])
        self.assertTrue(report["builder_file_exists"])
        self.assertFalse(report["builder_executable"])

    def test_explicit_bundle_executable_server_passes(self):
        with tempfile.TemporaryDirectory() as d:
            resource = Path(d)
            server = resource / "llama/bin/llama-server"
            server.parent.mkdir(parents=True)
            server.write_text("synthetic fixture; never executed")
            server.chmod(0o700)
            report = inspect(self.builder, self.matching_engine, resource)
        self.assertTrue(report["ok"])
        self.assertTrue(report["builder_executable"])

    def test_synthetic_divergence_is_detected(self):
        report = inspect(self.builder, 'let bundled = resourceURL("bin/llama-server")')
        self.assertFalse(report["paths_match"])
        self.assertFalse(report["ok"])

    def test_current_source_lookup_is_reported(self):
        root = Path(__file__).resolve().parents[1]
        report = inspect(
            (root / "packaging/build_app.sh").read_text(),
            (root / "app/BlenderMind/Sources/Engine.swift").read_text(),
        )
        self.assertEqual(report["builder_path"], "llama/bin/llama-server")
        self.assertEqual(report["engine_path"], "llama/bin/llama-server")
        self.assertTrue(report["ok"])

    def test_test_bundle_uses_own_profile_and_domain(self):
        root = Path(__file__).resolve().parents[1]
        swift = (root / "app/BlenderMind/Sources/Engine.swift").read_text()
        build = (root / "packaging/build_app.sh").read_text()
        for source in (swift, build):
            self.assertIn("com.mrstrxnge.blendermind.yardtest", source)
        self.assertNotIn("cleanupOrphans", swift)
        self.assertIn("UUID().uuidString", swift)
        self.assertIn("BM_TEST_PROFILE", build)
        for legacy in ("$RES/world", "$ROOT/world", ".usdz", "world.blend", "live.blend", "worker.fbx", ".glb"):
            self.assertNotIn(legacy, build)



if __name__ == "__main__":
    unittest.main()
