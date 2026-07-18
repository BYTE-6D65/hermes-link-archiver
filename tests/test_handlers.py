import unittest

import handlers


class DomainMatchingTests(unittest.TestCase):
    def test_strips_only_the_www_prefix(self):
        config = {
            "groups": {
                "code": {"capture": "archive", "domains": ["github.com"]},
                "general": {"capture": "log", "domains": []},
            }
        }

        self.assertEqual(
            handlers._match_domain("www.github.com", config), ("code", "archive")
        )

    def test_preserves_domains_that_begin_with_w(self):
        config = {
            "groups": {
                "reference": {
                    "capture": "archive",
                    "domains": ["web.example.com"],
                },
                "general": {"capture": "log", "domains": []},
            }
        }

        self.assertEqual(
            handlers._match_domain("web.example.com", config),
            ("reference", "archive"),
        )


if __name__ == "__main__":
    unittest.main()
