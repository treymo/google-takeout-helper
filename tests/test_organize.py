import unittest

import organize


class StrToBoolTest(unittest.TestCase):

    def test_valid_values(self):
        cases = [
            ('y', True), ('yes', True), ('t', True), ('true', True),
            ('on', True), ('1', True), ('Yes', True),
            ('n', False), ('no', False), ('f', False), ('false', False),
            ('off', False), ('0', False),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertIs(organize._strtobool(value), expected)

    def test_invalid_value(self):
        with self.assertRaises(ValueError):
            organize._strtobool('maybe')
