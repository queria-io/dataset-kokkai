import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from pipelines import kokkai


class NextMonthTest(unittest.TestCase):
    def test_moves_to_first_day_of_next_month(self):
        self.assertEqual(kokkai.next_month(date(2025, 11, 20)), date(2025, 12, 1))
        self.assertEqual(kokkai.next_month(date(2025, 12, 1)), date(2026, 1, 1))


class FetchMonthTest(unittest.TestCase):
    def fetched_span(self, month: str) -> tuple[date, date]:
        with tempfile.TemporaryDirectory() as out, mock.patch.object(kokkai, "speeches", return_value=iter([])) as speeches:
            kokkai.fetch_month(month, Path(out))
        return speeches.call_args.args

    def test_fetches_whole_month(self):
        self.assertEqual(self.fetched_span("2026-02"), (date(2026, 2, 1), date(2026, 2, 28)))

    def test_first_month_starts_at_first_diet(self):
        self.assertEqual(self.fetched_span("1947-05"), (date(1947, 5, 20), date(1947, 5, 31)))


if __name__ == "__main__":
    unittest.main()
