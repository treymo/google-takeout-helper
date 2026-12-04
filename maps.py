"""
Module for converting Google Maps saved lists to KML files.
"""

import csv
import math
import os
import re
import xml.etree.ElementTree as ET

KML_NAMESPACE = 'http://www.opengis.net/kml/2.2'
_DROPPED_PIN_URL = re.compile(
    r'/maps/search/(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)$')
_FEATURE_ID = re.compile(r'(0x[0-9a-f]+):0x[0-9a-f]+')
# The tables and the decode port S2CellId::ToPointRaw from s2geometry v0.11.1:
# https://github.com/google/s2geometry/tree/v0.11.1/src/s2
_POS_TO_IJ = ((0, 1, 3, 2), (0, 2, 3, 1), (3, 2, 0, 1), (3, 1, 0, 2))
_POS_TO_ORIENTATION = (1, 0, 0, 3)
_MAX_LEVEL = 30


def _st_to_uv(s):
    if s >= 0.5:
        return (4 * s * s - 1) / 3
    return (1 - 4 * (1 - s) * (1 - s)) / 3


def _cell_id_to_lat_lng(cell_id):
    """Returns the centre of an S2 cell as (latitude, longitude) degrees."""
    face = cell_id >> 61
    orientation = face & 1
    i = j = 0
    for level in range(1, _MAX_LEVEL + 1):
        position = (cell_id >> (61 - 2 * level)) & 3
        ij = _POS_TO_IJ[orientation][position]
        i = (i << 1) | (ij >> 1)
        j = (j << 1) | (ij & 1)
        orientation ^= _POS_TO_ORIENTATION[position]
    if cell_id & 1:
        delta = 1
    elif (i ^ (cell_id >> 2)) & 1:
        delta = 2
    else:
        delta = 0
    u = _st_to_uv((2 * i + delta) / (1 << 31))
    v = _st_to_uv((2 * j + delta) / (1 << 31))
    x, y, z = ((1, u, v), (-u, 1, v), (-u, -v, 1),
               (-1, -v, -u), (v, -1, -u), (v, u, -1))[face]
    return (math.degrees(math.atan2(z, math.hypot(x, y))),
            math.degrees(math.atan2(y, x)))


def _read_list(csv_path):
    """Returns the rows of a list CSV, or None when it lacks a header row."""
    with open(csv_path, newline='', encoding='utf-8-sig') as csv_file:
        rows = list(csv.reader(csv_file))
    for index, header in enumerate(rows):
        if 'Title' in header and 'URL' in header:
            break
    else:
        print('Skipping %s, because it does not hold a Title and URL header '
              'row. First row: %s' % (csv_path, rows[0] if rows else []))
        return None
    places = []
    for values in rows[index + 1:]:
        if not any(values):
            continue
        place = dict(zip(header, values))
        places.append({'title': place.get('Title', ''),
                       'note': place.get('Note', ''),
                       'comment': place.get('Comment', ''),
                       'url': place.get('URL', '')})
    return places


def _coordinates_from_url(url):
    """Returns the (latitude, longitude) of a pin or place URL, or None."""
    match = _DROPPED_PIN_URL.search(url)
    if match:
        return float(match.group(1)), float(match.group(2))
    match = _FEATURE_ID.search(url)
    if match:
        cell_id = int(match.group(1), 16)
        # S2CellId::is_valid: the face is below 6, and the lowest set bit
        # sits at an even position.
        if cell_id >> 61 < 6 and cell_id & -cell_id & 0x1555555555555555:
            return _cell_id_to_lat_lng(cell_id)
    return None


def _build_kml(list_name, placemarks):
    """Returns a KML document with one placemark per (row, coordinates)."""
    kml = ET.Element('kml', xmlns=KML_NAMESPACE)
    document = ET.SubElement(kml, 'Document')
    ET.SubElement(document, 'name').text = list_name
    for row, (latitude, longitude) in placemarks:
        placemark = ET.SubElement(document, 'Placemark')
        ET.SubElement(placemark, 'name').text = row['title']
        ET.SubElement(placemark, 'description').text = '\n'.join(
            value for value in (row['note'], row['comment'], row['url'])
            if value)
        point = ET.SubElement(placemark, 'Point')
        ET.SubElement(point, 'coordinates').text = '%s,%s' % (longitude,
                                                              latitude)
    return ET.tostring(kml, encoding='utf-8', xml_declaration=True)


def extract_saved_lists(lists_dir):
    """Writes one KML file per list CSV in lists_dir to lists_dir/kml/."""
    kml_dir = os.path.join(lists_dir, 'kml')
    for csv_name in sorted(os.listdir(lists_dir)):
        if not csv_name.endswith('.csv'):
            continue
        rows = _read_list(os.path.join(lists_dir, csv_name))
        if rows is None:
            continue
        list_name = csv_name[:-len('.csv')]
        placemarks = []
        for row in rows:
            coordinates = _coordinates_from_url(row['url'])
            if coordinates is None:
                print('Skipping a row without coordinates in list %s: %s %s' %
                      (list_name, row['title'], row['url']))
            else:
                placemarks.append((row, coordinates))
        print('List %s: skipped %d of %d rows' %
              (list_name, len(rows) - len(placemarks), len(rows)))
        if not placemarks:
            print('List %s: did not write a KML file, because zero rows have '
                  'coordinates' % list_name)
            continue
        os.makedirs(kml_dir, exist_ok=True)
        with open(os.path.join(kml_dir, list_name + '.kml'), 'wb') as kml_file:
            kml_file.write(_build_kml(list_name, placemarks))
