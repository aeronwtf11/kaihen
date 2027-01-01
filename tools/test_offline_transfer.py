# SPDX-License-Identifier: GPL-2.0-only
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import offline_transfer as transfer


class OfflineTransferTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.destination = self.root / "destination"

    def test_nested_empty_and_multichunk_files(self):
        (self.source / "empty").mkdir()
        (self.source / "nested").mkdir()
        (self.source / "zero.bin").write_bytes(b"")
        data = bytes(range(256)) * 9000
        (self.source / "nested" / "asset.bin").write_bytes(data)
        self.assertEqual(transfer.copy_verified(self.source, self.destination),
                         (2, len(data)))
        self.assertEqual((self.destination / "nested" / "asset.bin").read_bytes(),
                         data)
        self.assertTrue((self.destination / "empty").is_dir())
        self.assertEqual((self.destination / "zero.bin").read_bytes(), b"")
        self.assertFalse((self.destination / transfer.MARKER).exists())

    def test_empty_tree(self):
        self.assertEqual(transfer.copy_verified(self.source, self.destination),
                         (0, 0))
        self.assertEqual(list(self.destination.iterdir()), [])

    def test_existing_destination_untouched(self):
        self.destination.mkdir()
        existing = self.destination / "keep.bin"
        existing.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            transfer.copy_verified(self.source, self.destination)
        self.assertEqual(existing.read_bytes(), b"keep")

    def test_destination_inside_source(self):
        with self.assertRaises(ValueError):
            transfer.copy_verified(self.source, self.source / "nested")
        self.assertEqual(list(self.source.iterdir()), [])

    def test_symlink_rejected(self):
        (self.source / "file").write_bytes(b"x")
        try:
            (self.source / "link").symlink_to(self.source / "file")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            transfer.copy_verified(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_reserved_marker_rejected(self):
        (self.source / transfer.MARKER).write_text("reserved")
        with self.assertRaises(ValueError):
            transfer.copy_verified(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_case_collision_rejected(self):
        (self.source / "Asset").write_text("a")
        (self.source / "asset").write_text("b")
        if len(list(self.source.iterdir())) != 2:
            self.skipTest("case-insensitive host filesystem")
        with self.assertRaises(ValueError):
            transfer.copy_verified(self.source, self.destination)
        self.assertFalse(self.destination.exists())

    def test_failure_leaves_marker(self):
        (self.source / "asset").write_bytes(b"x")
        with mock.patch.object(transfer, "_copy_file", side_effect=OSError("I/O")):
            with self.assertRaises(OSError):
                transfer.copy_verified(self.source, self.destination)
        self.assertTrue((self.destination / transfer.MARKER).is_file())

    def test_readback_mismatch_leaves_marker(self):
        (self.source / "asset").write_bytes(b"x")
        with mock.patch.object(transfer, "_digest", return_value=(1, b"wrong")):
            with self.assertRaisesRegex(OSError, "verification failed"):
                transfer.copy_verified(self.source, self.destination)
        self.assertTrue((self.destination / transfer.MARKER).is_file())

    def test_bad_path_names(self):
        for name in ("..", "AUX.txt", "a?", "trailing.", "trailing ", "a\\b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                transfer._name_key(name)


if __name__ == "__main__":
    unittest.main()
