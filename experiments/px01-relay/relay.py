"""PX01 lab bridge. Only exact challenge frames are sent over SSH."""
import argparse
from pathlib import Path
import re
import secrets
import subprocess
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.exceptions import InvalidSignature

REQUEST = re.compile(rb'REQ ([0-9a-f]{64}) ([0-9a-f]{32})\n')
EVENTS = {b'KEY DOWN\n', b'KEY UP\n', b'AUTH OK\n', b'READY\n',
          b'LOCK UID\n', b'LOCK RNG\n', b'LOCK PLL\n', b'UID OK\n', b'BENCH ONLY\n'}


def ask(host, identity, frame):
    cmd = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
           '-o', 'ConnectTimeout=4', '-o', 'ClearAllForwardings=yes',
           '-o', 'ForwardAgent=no']
    if identity:
        cmd.extend(['-i', str(identity), '-o', 'IdentitiesOnly=yes'])
    cmd.extend(['--', host, '/usr/bin/python3 -I /opt/pillxa-signer/request.py'])
    result = subprocess.run(cmd, input=frame, stdout=subprocess.PIPE, timeout=9, check=True)
    if result.stdout == b'DENIED':
        raise PermissionError('Device not registered')
    return result.stdout


def exchange(frame, public_key, transport):
    match = REQUEST.fullmatch(frame)
    if not match:
        return None
    packet = transport(frame)
    expected = b'PX01' + bytes.fromhex(b''.join(match.groups()).decode('ascii'))
    if len(packet) != 124 or packet[:52] != expected or packet[52:60] == bytes(8):
        raise ValueError('Mismatched token')
    public_key.verify(packet[60:], packet[:60])
    return packet.hex().encode('ascii') + b'\n'


def listen(port, key, transport):
    import serial
    with serial.Serial(port, 115200, timeout=1, write_timeout=1) as device:
        print('Listening', port, '115200 8N1', flush=True)
        while True:
            frame = device.read_until(b'\n', 256)
            if frame in EVENTS:
                print(frame.decode().strip(), flush=True)
            try:
                response = exchange(frame, key, transport)
                if response:
                    device.write(response)
                    print('Signed token forwarded', flush=True)
            except (OSError, ValueError, InvalidSignature, subprocess.SubprocessError) as exc:
                print('No authorization:', type(exc).__name__, flush=True)
                time.sleep(.25)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', required=True)
    parser.add_argument('--identity', type=Path)
    parser.add_argument('--public', type=Path, required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--port')
    modes.add_argument('--check', type=Path, help='UID hash file for an offline-board smoke test')
    args = parser.parse_args()
    pk = Ed25519PublicKey.from_public_bytes(args.public.read_bytes())

    def transport(frame):
        return ask(args.host, args.identity, frame)

    if args.check:
        uid = args.check.read_bytes().strip()
        challenge = b'REQ ' + uid + b' ' + secrets.token_hex(16).encode() + b'\n'
        if exchange(challenge, pk, transport) is None:
            parser.error('Invalid UID hash file')
        print('PASS live signer: Ed25519, UID and nonce')
    else:
        listen(args.port, pk, transport)
