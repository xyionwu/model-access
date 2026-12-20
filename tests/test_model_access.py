"""Exercise the distributable skill independently of any campaign project."""
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

SKILL = Path(__file__).resolve().parents[1] / "skills/model-access"
sys.path.insert(0, str(SKILL / "scripts"))
import model_access


class ModelAccessTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.registry = self.root / "registry"
        shutil.copytree(SKILL / "assets/example-registry", self.registry)

    def test_fixed_explicit_and_native_routes(self):
        registry = model_access.Registry(self.registry)
        default = registry.resolve("example-solver/high")
        self.assertEqual(default["access_id"], "example-responses")
        self.assertEqual(default["parameters"]["reasoning_effort"], "high")
        backup = registry.resolve("example-solver/backup/task-defaults")
        self.assertEqual(backup["access_id"], "example-backup")
        native = registry.resolve("native-example/default")
        self.assertEqual(native["access"]["runtime"], "codex")

    def test_duplicate_keys_rejected(self):
        path = self.root / "duplicate.yaml"
        path.write_text("x: 1\nx: 2\n")
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            model_access.read_config(path)

    def test_inline_secret_rejected(self):
        path = self.registry / "providers.yaml"
        config = yaml.safe_load(path.read_text())
        config["accesses"]["example-api"]["credential"]["api_key"] = "secret-sentinel"
        path.write_text(yaml.safe_dump(config))
        with self.assertRaisesRegex(ValueError, "unknown fields"):
            model_access.Registry(self.registry)

    def test_unsupported_rotation_rejected(self):
        path = self.registry / "models/example-solver.yaml"
        config = yaml.safe_load(path.read_text())
        config["selection"]["strategy"] = "round_robin"
        path.write_text(yaml.safe_dump(config))
        with self.assertRaisesRegex(ValueError, "Only fixed"):
            model_access.Registry(self.registry)

    def test_file_credentials_are_literal_and_take_precedence(self):
        path = self.root / "existing.env"
        marker = self.root / "not-executed"
        path.write_text(f'OTHER=$(touch {marker})\nKEY=first\nexport KEY="literal#value" # comment\n')
        ref = {"env": "KEY", "file": str(path)}
        with patch.dict(os.environ, {"KEY": "wrong-inherited-key"}):
            self.assertEqual(model_access.read_credential(ref), "literal#value")
            self.assertFalse(marker.exists())
            path.write_text("KEY=rotated\n")
            self.assertEqual(model_access.read_credential(ref), "rotated")
            path.write_text("KEY='unterminated-secret\n")
            with self.assertRaises(ValueError) as error:
                model_access.read_credential(ref)
            self.assertNotIn("unterminated-secret", str(error.exception))
            path.unlink()
            with self.assertRaisesRegex(ValueError, "Cannot read"):
                model_access.read_credential(ref)
