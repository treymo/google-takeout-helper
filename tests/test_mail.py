import contextlib
import io
import mailbox
import os
import tempfile
import unittest
from email.message import EmailMessage

import mail


class ExtractMailAttachmentsTest(unittest.TestCase):

    def test_writes_attachment(self):
        with tempfile.TemporaryDirectory() as tmp:
            mbox_path = os.path.join(tmp, 'all.mbox')
            message = EmailMessage()
            message.set_content('body')
            message.add_attachment(b'data', maintype='application',
                                   subtype='pdf', filename='invoice.pdf')
            mbox = mailbox.mbox(mbox_path)
            mbox.add(message)
            mbox.close()

            with contextlib.redirect_stdout(io.StringIO()):
                mail.extract_mail_attachments(mbox_path)

            with open(os.path.join(tmp, 'extracted_attachments',
                                   'invoice.pdf'), 'rb') as attachment:
                self.assertEqual(attachment.read(), b'data')
