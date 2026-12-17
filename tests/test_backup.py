import unittest
from dataclasses import asdict
from zipfile import ZipFile
from io import BytesIO

from app import Book, Member, create_backup_bytes, validate_backup_bytes


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = {
            "books.json": [asdict(Book("B001", "Python Basics", "A. Author", "9780000000001", 2024))],
            "members.json": [asdict(Member("M001", "Sam Reader", "sam@example.test"))],
            "loans.json": [],
            "reservations.json": [],
            "activity.json": [],
        }

    def test_backup_round_trip(self):
        restored = validate_backup_bytes(create_backup_bytes(self.snapshot))
        self.assertIn("B001", restored["books"])
        self.assertIn("M001", restored["members"])
        self.assertEqual(restored["loans"], [])

    def test_reject_empty_and_non_zip_files(self):
        for content in (b"", b"not a zip file"):
            with self.subTest(content=content):
                with self.assertRaises(ValueError):
                    validate_backup_bytes(content)

    def test_reject_archive_with_wrong_members(self):
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            archive.writestr("manifest.json", "{}")
        with self.assertRaises(ValueError):
            validate_backup_bytes(buffer.getvalue())

    def test_reject_duplicate_book_ids(self):
        bad_snapshot = dict(self.snapshot)
        bad_snapshot["books.json"] = self.snapshot["books.json"] * 2
        with self.assertRaises(ValueError):
            validate_backup_bytes(create_backup_bytes(bad_snapshot))


if __name__ == "__main__":
    unittest.main()
