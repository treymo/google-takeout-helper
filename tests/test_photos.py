import contextlib
import io
import os
import pathlib
import sys
import tarfile
import tempfile
import types
import unittest
import zipfile
from unittest import mock


def _fake_strtobool(answer):
    return int(answer == 'y')


# photos.py imports distutils, which Python 3.12 removed.
distutils_stub = types.ModuleType('distutils')
distutils_stub.util = types.SimpleNamespace(strtobool=_fake_strtobool)
with mock.patch.dict(sys.modules, {
        'distutils': distutils_stub,
        'distutils.core': types.ModuleType('distutils.core')}):
    import photos


def _make_archive(path, names):
    if path.endswith('.zip'):
        with zipfile.ZipFile(path, 'w') as archive:
            for name in names:
                archive.writestr(name, b'x')
    else:
        with tarfile.open(path, 'w:gz') as archive:
            for name in names:
                info = tarfile.TarInfo(name)
                info.size = 1
                archive.addfile(info, io.BytesIO(b'x'))


class UnarchiveArchivesTest(unittest.TestCase):

    # Python 3.13 and earlier extract with fully_trusted_filter by default, so
    # a crafted Takeout archive could write through a symlink to any path the
    # user can write.
    @mock.patch.object(tarfile.TarFile, 'extraction_filter',
                       staticmethod(tarfile.fully_trusted_filter))
    def test_symlink_member_cannot_write_outside_takeout_dir(self):
        with tempfile.TemporaryDirectory() as takeout_dir, \
                tempfile.TemporaryDirectory() as outside_dir:
            archive = os.path.join(takeout_dir, 'takeout-001.tgz')
            with tarfile.open(archive, 'w:gz') as tar:
                link = tarfile.TarInfo('escape')
                link.type = tarfile.SYMTYPE
                link.linkname = outside_dir
                tar.addfile(link)
                payload = b'payload'
                member = tarfile.TarInfo('escape/payload.txt')
                member.size = len(payload)
                tar.addfile(member, io.BytesIO(payload))

            with self.assertRaises(tarfile.FilterError):
                photos._unarchive_archives(takeout_dir)
            self.assertFalse(
                os.path.exists(os.path.join(outside_dir, 'payload.txt')))


class OrganizePhotosTakeoutTest(unittest.TestCase):

    def test_organize_photos_takeout(self):
        takeout_archives = {'takeout-001.zip', 'takeout-002.tgz'}
        cases = [(['n', 'n'], takeout_archives), (['n', 'y'], set())]
        for answers, remaining_archives in cases:
            with (self.subTest(answers=answers),
                  tempfile.TemporaryDirectory() as tmp):
                _make_archive(os.path.join(tmp, 'takeout-001.zip'), [
                    'Takeout/Google Photos/A/a.jpg',
                    'Takeout/Google Photos/A/a.jpg.json',
                    'Takeout/Mail/keep.json',
                ])
                _make_archive(os.path.join(tmp, 'takeout-002.tgz'), [
                    'Takeout/Google Photos/B/b.jpg',
                    'Takeout/Google Photos/B/b.jpg.json',
                ])
                _make_archive(os.path.join(tmp, 'other.zip'),
                              ['Takeout/Google Photos/C/c.jpg'])

                with (mock.patch('builtins.input',
                                 side_effect=answers) as input_mock,
                      contextlib.redirect_stdout(io.StringIO())):
                    photos.organize_photos_takeout(tmp)

                self.assertEqual(input_mock.call_args_list, [
                    mock.call('Convert HEIC to JPG and keep original? y/n: '),
                    mock.call('Delete all takeout archives? y/n: '),
                ])
                found = {path.relative_to(tmp).as_posix()
                         for path in pathlib.Path(tmp).rglob('*')
                         if path.is_file()}
                self.assertEqual(found, {
                    'Takeout/Google Photos/A/a.jpg',
                    'Takeout/Google Photos/B/b.jpg',
                    'Takeout/Mail/keep.json',
                    'other.zip',
                } | remaining_archives)

    def test_organize_photos_takeout_converts_uppercase_heic(self):
        image_module = mock.MagicMock()
        with tempfile.TemporaryDirectory() as tmp:
            _make_archive(os.path.join(tmp, 'takeout-001.zip'), [
                'Takeout/Google Photos/A/IMG.HEIC',
                'Takeout/Google Photos/A/low.heic',
                'Takeout/Mail/X.HEIC',
            ])

            with (mock.patch.dict(sys.modules, {
                      'wand': mock.MagicMock(),
                      'wand.image': image_module}),
                  mock.patch('builtins.input', side_effect=['y', 'n']),
                  contextlib.redirect_stdout(io.StringIO())):
                photos.organize_photos_takeout(tmp)

            album = os.path.join(tmp, 'Takeout', 'Google Photos', 'A')
            image = image_module.Image
            image.assert_called_once_with(
                filename=os.path.join(album, 'IMG.HEIC'))
            original = image.return_value.__enter__.return_value
            original.convert.assert_called_once_with('jpeg')
            converted = original.convert.return_value.__enter__.return_value
            converted.save.assert_called_once_with(
                filename=os.path.join(album, 'IMG.jpg'))
