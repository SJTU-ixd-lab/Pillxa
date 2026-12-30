import unittest
from unittest.mock import Mock

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from relay import exchange


class RelayTest(unittest.TestCase):
    def setUp(self):
        key = Ed25519PrivateKey.generate()
        self.pub = key.public_key()
        self.frame = b'REQ ' + b'aa'*32 + b' ' + b'bb'*16 + b'\n'
        body = b'PX01'+bytes([170])*32+bytes([187])*16+(123).to_bytes(8, 'big')
        self.packet = body + key.sign(body)

    def test_response(self):
        self.assertEqual(exchange(self.frame, self.pub, lambda _: self.packet),
                         self.packet.hex().encode()+b'\n')

    def test_local_only(self):
        transport = Mock()
        for frame in (b'KEY UP\n', b'READY\n', self.frame[:-1], b'x'+self.frame):
            self.assertIsNone(exchange(frame, self.pub, transport))
        transport.assert_not_called()

    def test_wrong_session(self):
        with self.assertRaises(ValueError):
            exchange(self.frame.replace(b'bb', b'ee'), self.pub, lambda _: self.packet)

    def test_changed_signature(self):
        bad = self.packet[:-1]+bytes([self.packet[-1]^1])
        with self.assertRaises(InvalidSignature):
            exchange(self.frame, self.pub, lambda _: bad)


if __name__ == '__main__':
    unittest.main()
