from __future__ import annotations

import unittest

from jira_research.utils import parse_datetime


class UtilsTests(unittest.TestCase):
    def test_parse_datetime_treats_mysql_null_strings_as_missing(self) -> None:
        self.assertIsNone(parse_datetime("NULL"))
        self.assertIsNone(parse_datetime(r"\N"))
        self.assertIsNone(parse_datetime("(NULL)"))


if __name__ == "__main__":
    unittest.main()
