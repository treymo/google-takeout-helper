import io
import os
import sys
import tarfile
import tempfile
import types
import unittest
from unittest import mock

# photos.py imports distutils, which Python 3.12 removed.
with mock.patch.dict(sys.modules, {
        'distutils': types.ModuleType('distutils'),
        'distutils.core': types.ModuleType('distutils.core')}):
    import photos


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
