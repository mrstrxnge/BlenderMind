"""Exercise exporter return checks without loading assets or invoking Blender."""
import ast
from pathlib import Path
import unittest
from unittest.mock import MagicMock


class ExportContract(unittest.TestCase):
    def test_cancellation_cannot_report_stale_artifact(self):
        count = 0
        for path in sorted((Path(__file__).resolve().parents[1] / "world").glob("*.py")):
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or ast.unparse(node.func) not in {
                    "bpy.ops.wm.save_as_mainfile", "bpy.ops.wm.usd_export", "bpy.ops.export_scene.gltf"
                }:
                    continue
                count += 1
                with self.subTest(file=path.name, line=node.lineno):
                    guard = next((g for g in ast.walk(tree) if isinstance(g, ast.If)
                                  and node in ast.walk(g.test)), None)
                    self.assertIsNotNone(guard)
                    for status in ("FINISHED", "CANCELLED"):
                        fake = MagicMock(return_value={status})
                        node.func = ast.Name(id="export", ctx=ast.Load())
                        node.args, node.keywords = [], []
                        expr = ast.fix_missing_locations(ast.Expression(guard.test))
                        self.assertEqual(eval(compile(expr, str(path), "eval"), {"export": fake}),
                                         status == "CANCELLED")
                    self.assertIsInstance(guard.body[0], ast.Raise)
        self.assertGreaterEqual(count, 12)
