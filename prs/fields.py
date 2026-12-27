# Encryption helpers for sensitive values (national identifiers, business licences)

import base64
import hashlib
import hmac

from Crypto.Cipher import AES
from django.conf import settings
from django.db import models

NONCE_SIZE = 16
TAG_SIZE = 16


def _key():
    return settings.ENCRYPTION_KEY.encode()


def normalise(value):
    """Keep letters and digits only, in capitals, so 'ab 12-3' and 'AB123' count as the same value."""
    return ''.join(ch for ch in str(value) if ch.isalnum()).upper()


def lookup_hash(value):
    """Keyed hash used to spot duplicates without decrypting anything.

    Encrypting the same value twice gives different results, so the encrypted
    column cannot be compared. This hash can, and is useless without the key.
    """
    lookup_key = hmac.new(_key(), b'prs-lookup', hashlib.sha256).digest()
    return hmac.new(lookup_key, normalise(value).encode(), hashlib.sha256).hexdigest()


def mask(value):
    """Show only the last four characters, or nothing if the value is short."""
    return '••••' + (value[-4:] if len(value) >= 8 else '')


# Custom field that stores its text encrypted with AES-256 (EAX mode)
class EncryptedCharField(models.CharField):
    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        raw = base64.b64decode(value)
        nonce = raw[:NONCE_SIZE]
        tag = raw[NONCE_SIZE:NONCE_SIZE + TAG_SIZE]
        cipher = AES.new(_key(), AES.MODE_EAX, nonce=nonce)
        # Raises ValueError if the stored value was changed or the key is wrong
        return cipher.decrypt_and_verify(raw[NONCE_SIZE + TAG_SIZE:], tag).decode()

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None:
            return value
        cipher = AES.new(_key(), AES.MODE_EAX, nonce=None)
        ciphertext, tag = cipher.encrypt_and_digest(value.encode())
        return base64.b64encode(cipher.nonce + tag + ciphertext).decode()
