import contextlib
import io
import os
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
            (SEARCH_URL, None),
            ('https://www.google.com/maps/place/Cafe/data=!4m2!3m1!1s0x0:0x1d',
             None),
            ('https://www.google.com/maps/place/Cafe/data=!4m2!3m1!1s'
             '0xf000000000000001:0x1d', None),
        ]
        for url, expected in cases:
            with self.subTest(url=url):
                self.assertEqual(maps._coordinates_from_url(url), expected)

    def test_place_url_decodes_near_the_place(self):
        # https://en.wikipedia.org/wiki/Empire_State_Building states
        # (40.7484, -73.9857).
        lat, lng = maps._coordinates_from_url(PLACE_URL)
        self.assertAlmostEqual(lat, 40.7484, delta=0.001)
        self.assertAlmostEqual(lng, -73.9857, delta=0.001)


class CellIdToLatLngTest(unittest.TestCase):

    def test_published_vector(self):
        # https://pypi.org/project/s2cell/ states this cell ID and point.
        lat, lng = maps._cell_id_to_lat_lng(3383781119341101056)
        self.assertAlmostEqual(lat, -10.452552407574101, delta=1e-6)
        self.assertAlmostEqual(lng, 105.6412526632361, delta=1e-6)

    def test_face_centres(self):
        cases = [
            (0, 0, 0), (1, 0, 90), (2, 90, None),
            (3, 0, 180), (4, 0, -90), (5, -90, None),
        ]
        for face, lat, lng in cases:
            with self.subTest(face=face):
                got_lat, got_lng = maps._cell_id_to_lat_lng(
                    (2 * face + 1) << 60)
                self.assertAlmostEqual(got_lat, lat, delta=1e-6)
                if lng == 180:
                    self.assertAlmostEqual(abs(got_lng), 180, delta=1e-6)
                elif lng is not None:
                    self.assertAlmostEqual(got_lng, lng, delta=1e-6)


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
