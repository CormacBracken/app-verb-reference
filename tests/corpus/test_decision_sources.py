"""Durability checks for saved production decision sources."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from tooling.corpus.common import write
from tooling.production import lean_forms


class SavedDecisionSourcesTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        subprocess.run(('git', 'init', '-q', str(self.root)), check=True,
                       capture_output=True)

    def tearDown(self):
        self.temporary.cleanup()

    def test_tracked_source_missing_with_whole_directory_raises(self):
        directory = self.root / lean_forms.DECISIONS_DIR
        tracked = directory / 'batch-001-decisions.json'
        write(tracked, {'records': []})
        subprocess.run(('git', '-C', str(self.root), 'add',
                        tracked.relative_to(self.root).as_posix()),
                       check=True, capture_output=True)

        tracked.unlink()
        directory.rmdir()
        self.assertFalse(directory.exists())

        with self.assertRaisesRegex(
                lean_forms.DurableDecisionError,
                'Tracked decision source.*missing from disk'):
            lean_forms.saved_decision_sources(root=self.root)

    def test_absent_directory_without_tracked_sources_is_empty(self):
        self.assertFalse((self.root / lean_forms.DECISIONS_DIR).exists())
        self.assertEqual([], lean_forms.saved_decision_sources(root=self.root))


if __name__ == '__main__':
    unittest.main()
