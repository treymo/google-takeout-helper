"""
Module for converting Google Maps saved lists to KML files.
"""

import csv
import os
import re
import xml.etree.ElementTree as ET

KML_NAMESPACE = 'http://www.opengis.net/kml/2.2'
_DROPPED_PIN_URL = re.compile(
    r'/maps/search/(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)$')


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
    """Returns the (latitude, longitude) in a dropped-pin URL, or None."""
    match = _DROPPED_PIN_URL.search(url)
    if not match:
        return None
    return float(match.group(1)), float(match.group(2))


_ORGANIC_MAPS_NAMESPACE = 'https://omaps.app'
# Takeout omits list icons
# (https://developers.google.com/data-portability/schema-reference/save), so
# each default Google Maps list takes an Organic Maps color and icon from
# https://github.com/organicmaps/organicmaps/blob/2026.12.02-5-android/libs/kml/types.hpp
_PIN_STYLE_BY_LIST_NAME = {
    'Favorites': ('red', None),
    'Want to go': ('green', None),
    'Travel plans': ('blue', 'Airport'),
}


def _build_kml(list_name, placemarks):
    """Returns a KML document with one placemark per (row, coordinates)."""
    kml = ET.Element('kml', xmlns=KML_NAMESPACE)
    document = ET.SubElement(kml, 'Document')
    ET.SubElement(document, 'name').text = list_name
    color, icon = _PIN_STYLE_BY_LIST_NAME.get(list_name, (None, None))
    for row, (latitude, longitude) in placemarks:
        placemark = ET.SubElement(document, 'Placemark')
        ET.SubElement(placemark, 'name').text = row['title']
        ET.SubElement(placemark, 'description').text = '\n'.join(
            value for value in (row['note'], row['comment'], row['url'])
            if value)
        if color:
            ET.SubElement(placemark, 'styleUrl').text = '#placemark-' + color
        if icon:
            extended_data = ET.SubElement(
                placemark, 'ExtendedData',
                {'xmlns:mwm': _ORGANIC_MAPS_NAMESPACE})
            # Organic Maps compares the literal tag "mwm:icon", so the tag
            # cannot carry the prefix ElementTree writes for a {namespace} tag:
            # https://github.com/organicmaps/organicmaps/blob/2026.12.02-5-android/libs/kml/serdes.cpp#L1511-L1513
            ET.SubElement(extended_data, 'mwm:icon').text = icon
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
