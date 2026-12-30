import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

SNIPPET = (
    "from super_memory.state import DEFAULT_STATE_DIR as s;"
    "from super_memory.wiki import DEFAULT_WIKI_DIR as w;"
    "print(s); print(w)"
)


class DefaultDirTests(unittest.TestCase):
    def defaults(self, env_extra):
        env = dict(os.environ, PYTHONPATH=f"{REPO / 'src'}:{REPO}")
        env.pop("SUPER_MEMORY_DIR", None)
        env.update(env_extra)
        out = subprocess.run([sys.executable, "-c", SNIPPET], env=env,
                             capture_output=True, text=True, check=True)
        state, wiki = out.stdout.splitlines()
        return Path(state), Path(wiki)

    def test_default_falls_back_to_home(self):
        state, wiki = self.defaults({})
        self.assertEqual(state, Path.home() / ".super-memory")
        self.assertEqual(wiki, Path.home() / ".super-memory" / "wiki")

    def test_super_memory_dir_overrides_both(self):
        with tempfile.TemporaryDirectory() as tmp:
            state, wiki = self.defaults({"SUPER_MEMORY_DIR": tmp})
            self.assertEqual(state, Path(tmp))
            self.assertEqual(wiki, Path(tmp) / "wiki")

    def test_super_memory_dir_expands_tilde(self):
        state, _ = self.defaults({"SUPER_MEMORY_DIR": "~/sm-tilde-test"})
        self.assertEqual(state, Path.home() / "sm-tilde-test")


if __name__ == "__main__":
    unittest.main()
