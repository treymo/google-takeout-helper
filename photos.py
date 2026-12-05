"""
This module extracts and does some simple cleanup of Google Photos takeout
archives.

WARNING: organize_photos_takeout deletes every JSON metadata file under
Takeout/Google Photos without a prompt.
"""

import distutils.core
import os
import tarfile
import zipfile


# Path to the Google Photos data directory in the extracted takeout data.
# When extracted the photos will be in: <takeout_dir>/Takeout/Google Photos/
PHOTOS_SUBDIR = ('Takeout', 'Google Photos')


def _list_takeout_archives(takeout_dir):
    """Lists the full path of all Google Takeout archives."""
    return [os.path.join(takeout_dir, filename)
            for filename in os.listdir(takeout_dir)
            if filename.startswith('takeout') and
            filename.endswith(('.zip', '.tgz'))]


def _list_photos_files(takeout_dir, suffix):
    """Lists the full path of each Photos data file ending with suffix."""
    return [os.path.join(dirpath, name)
            for dirpath, _, filenames in os.walk(os.path.join(takeout_dir,
                                                              *PHOTOS_SUBDIR))
            for name in filenames if name.endswith(suffix)]


def _unarchive_archives(takeout_dir):
    """Extracts all archives to the archive directory."""
    for archive in _list_takeout_archives(takeout_dir):
        print('unarchiveing: ', archive)
        if archive.endswith(".zip"):
            with zipfile.ZipFile(archive, 'r') as zip_ref:
                zip_ref.extractall(takeout_dir)
        else:
            with tarfile.open(archive) as tar:
                tar.extractall(takeout_dir, filter='data')


def _convert_heic_files(takeout_dir):
    """Convert HEIC files to JPG in place and keep the original."""
    from wand.image import Image
    for heic_file in _list_photos_files(takeout_dir, '.HEIC'):
        with Image(filename=heic_file) as original:
            with original.convert('jpeg') as converted:
                jpg_file = os.path.splitext(heic_file)[0] + '.jpg'
                print('Saved converted JPG: ', jpg_file)
                converted.save(filename=jpg_file)


def _delete_metadata_files(takeout_dir):
    """Deletes all metadata files in the Photos data."""
    for metadata_file in _list_photos_files(takeout_dir, '.json'):
        os.remove(metadata_file)


def _clean_up(takeout_dir, delete_archives):
    """Cleans up extra files and the compressed archives."""
    _delete_metadata_files(takeout_dir)
    if delete_archives:
        takeout_archives = _list_takeout_archives(takeout_dir)
        for archive in takeout_archives:
            print('deleting archive: ', archive)
            os.remove(archive)
    else:
        print('Not deleting archives.')


def organize_photos_takeout(takeout_dir):
    _unarchive_archives(takeout_dir)

    answer = input('Convert HEIC to JPG and keep original? y/n: ')
    answer = distutils.util.strtobool(answer)
    if answer:
        _convert_heic_files(takeout_dir)

    answer = input('Delete all takeout archives? y/n: ')
    answer = distutils.util.strtobool(answer)
    _clean_up(takeout_dir, answer)
