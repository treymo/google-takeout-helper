import contextlib
import io
import os
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET

import maps

PIN_URL = 'https://www.google.com/maps/search/48.8584,2.2945'
SEARCH_URL = 'https://www.google.com/maps/search/coffee+shop'
PLACE_URL = ('https://www.google.com/maps/place/Empire+State+Building/'
             'data=!4m2!3m1!1s0x89c259a9b3117469:0xd134e199a405a163')
NS = {'kml': 'http://www.opengis.net/kml/2.2'}


def _write(path, content):
    with open(path, 'w', encoding='utf-8') as csv_file:
        csv_file.write(content)


class CoordinatesFromUrlTest(unittest.TestCase):

    def test_urls(self):
        cases = [
            (PIN_URL, (48.8584, 2.2945)),
            ('https://www.google.com/maps/search/-33.8568,-73.9857',
             (-33.8568, -73.9857)),
            (PLACE_URL, None),
            (SEARCH_URL, None),
        ]
        for url, expected in cases:
            with self.subTest(url=url):
                self.assertEqual(maps._coordinates_from_url(url), expected)


class ReadListTest(unittest.TestCase):

    def test_read_list(self):
        cases = [
            ('Title,Note,URL\nCafe,good,u1\n',
             [{'title': 'Cafe', 'note': 'good', 'comment': '', 'url': 'u1'}]),
            ('Trip ideas\n\nTitle,Note,URL,Tags,Comment\nCafe,,u1,food,c1\n',
             [{'title': 'Cafe', 'note': '', 'comment': 'c1', 'url': 'u1'}]),
            ('Title,Note,URL\nCafe,,u1\n\nPark,,u2\n',
             [{'title': 'Cafe', 'note': '', 'comment': '', 'url': 'u1'},
              {'title': 'Park', 'note': '', 'comment': '', 'url': 'u2'}]),
        ]
        for content, expected in cases:
            with self.subTest(content=content):
                with tempfile.TemporaryDirectory() as lists_dir:
                    csv_path = os.path.join(lists_dir, 'list.csv')
                    _write(csv_path, content)
                    self.assertEqual(maps._read_list(csv_path), expected)

    def test_read_list_without_header(self):
        with tempfile.TemporaryDirectory() as lists_dir:
            csv_path = os.path.join(lists_dir, 'list.csv')
            _write(csv_path, 'Name,Link\nCafe,u1\n')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertIsNone(maps._read_list(csv_path))
            self.assertEqual(
                output.getvalue(),
                "Skipping %s, because it does not hold a Title and URL header "
                "row. First row: ['Name', 'Link']\n" % csv_path)


class BuildKmlTest(unittest.TestCase):

    def test_build_kml(self):
        row = {'title': 'Fish & <Chips>', 'note': 'good', 'comment': '',
               'url': 'u1'}
        kml = maps._build_kml('Trip', [(row, (48.8584, 2.2945))])
        self.assertIn(b'<kml xmlns=', kml)
        self.assertNotIn(b'ns0:', kml)
        document = ET.fromstring(kml).find('kml:Document', NS)
        self.assertEqual(document.findtext('kml:name', namespaces=NS), 'Trip')
        placemark = document.find('kml:Placemark', NS)
        self.assertEqual(placemark.findtext('kml:name', namespaces=NS),
                         'Fish & <Chips>')
        self.assertEqual(placemark.findtext('kml:description', namespaces=NS),
                         'good\nu1')
        self.assertEqual(
            placemark.findtext('kml:Point/kml:coordinates', namespaces=NS),
            '2.2945,48.8584')

    def test_build_kml_list_style(self):
        row = {'title': 'Cafe', 'note': '', 'comment': '', 'url': 'u1'}
        cases = [
            ('Want to go', '#placemark-green', []),
            ('Travel plans', '#placemark-blue', [b'Airport']),
            ('Trip', None, []),
        ]
        for list_name, style_url, icons in cases:
            with self.subTest(list_name=list_name):
                kml = maps._build_kml(list_name, [(row, (48.8584, 2.2945))])
                placemark = ET.fromstring(kml).find(
                    'kml:Document/kml:Placemark', NS)
                self.assertEqual(
                    placemark.findtext('kml:styleUrl', namespaces=NS),
                    style_url)
                self.assertEqual(
                    re.findall(rb'<mwm:icon>(\w+)</mwm:icon>', kml), icons)


class ExtractSavedListsTest(unittest.TestCase):

    def test_extract_saved_lists(self):
        with tempfile.TemporaryDirectory() as lists_dir:
            mixed_path = os.path.join(lists_dir, 'Mixed.csv')
            _write(mixed_path, 'Title,Note,URL\nPin,,"%s"\nCafe,,%s\n' %
                   (PIN_URL, SEARCH_URL))
            _write(os.path.join(lists_dir, 'Unplaced.csv'),
                   'Title,Note,URL\nCafe,,%s\n' % SEARCH_URL)
            _write(os.path.join(lists_dir, 'Broken.csv'),
                   'Name,Link\nCafe,u1\n')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                maps.extract_saved_lists(lists_dir)
            lines = output.getvalue().splitlines()
            self.assertIn('Skipping a row without coordinates in list Mixed: '
                          'Cafe ' + SEARCH_URL, lines)
            self.assertIn('List Mixed: skipped 1 of 2 rows', lines)
            self.assertIn('List Unplaced: did not write a KML file, because '
                          'zero rows have coordinates', lines)
            kml_dir = os.path.join(lists_dir, 'kml')
            self.assertEqual(os.listdir(kml_dir), ['Mixed.kml'])
            document = ET.parse(os.path.join(kml_dir, 'Mixed.kml')).find(
                'kml:Document', NS)
            self.assertEqual(document.findtext('kml:name', namespaces=NS),
                             'Mixed')
            self.assertEqual(len(document.findall('kml:Placemark', NS)), 1)

            _write(mixed_path, 'Title,Note,URL\nNew pin,,"%s"\n' % PIN_URL)
            with contextlib.redirect_stdout(io.StringIO()):
                maps.extract_saved_lists(lists_dir)
            self.assertEqual(
                ET.parse(os.path.join(kml_dir, 'Mixed.kml')).findtext(
                    'kml:Document/kml:Placemark/kml:name', namespaces=NS),
                'New pin')
