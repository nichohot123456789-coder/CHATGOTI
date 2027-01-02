import tempfile
import unittest
from pathlib import Path

from setup_ghost_cpu import patch_training_only_wandb_imports


class GhostInstallerPatchTests(unittest.TestCase):
    def test_removes_only_training_wandb_imports(self):
        with tempfile.TemporaryDirectory() as temp:
            ghost = Path(temp)
            source = (
                "import torch\n"
                "import wandb\n"
                "from lightning.pytorch.loggers import WandbLogger\n"
                "class BlenderModule: pass\n"
                "def inference(): return torch.ones(1)\n"
            )
            (ghost / "train_blender.py").write_text(source, encoding="utf-8")

            patch_training_only_wandb_imports(ghost)
            patched = (ghost / "train_blender.py").read_text(encoding="utf-8")

            self.assertNotIn("import wandb", patched)
            self.assertNotIn("WandbLogger", patched)
            self.assertIn("import torch", patched)
            self.assertIn("class BlenderModule", patched)

            # A retry after an interrupted installation must be harmless.
            patch_training_only_wandb_imports(ghost)
            self.assertEqual(
                patched,
                (ghost / "train_blender.py").read_text(encoding="utf-8"),
            )

    def test_fails_clearly_when_upstream_file_is_missing(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(RuntimeError, "train_blender.py"):
                patch_training_only_wandb_imports(temp)


if __name__ == "__main__":
    unittest.main()
