import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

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


class MainTest(unittest.TestCase):

    def test_maps_lists_dir_writes_kml(self):
        with tempfile.TemporaryDirectory() as lists_dir:
            with open(os.path.join(lists_dir, 'Trip.csv'), 'w',
                      encoding='utf-8') as csv_file:
                csv_file.write('Title,URL\nPin,"https://www.google.com/maps/'
                               'search/48.8584,2.2945"\n')
            argv = ['organize.py', '--maps_lists_dir', lists_dir]
            with mock.patch.object(sys, 'argv', argv):
                with contextlib.redirect_stdout(io.StringIO()):
                    organize.main()
            self.assertTrue(
                os.path.isfile(os.path.join(lists_dir, 'kml', 'Trip.kml')))
