# SPDX-License-Identifier: GPL-3.0-or-later
"""A certificate made by this computer, so browsers of the local network accept to use the camera.

Browsers only give access to the camera on https pages, and Python can use a certificate but not make
one. The key is made once and stays on this computer; the encryption itself is done by OpenSSL.
"""
import base64
import hashlib
import ipaddress
import os
import secrets
import ssl
from datetime import datetime, timedelta, timezone

DAYS = 800  # phones refuse more than 825
SMALL_PRIMES = [n for n in range(3, 2000, 2) if all(n % d for d in range(3, int(n ** 0.5) + 1, 2))]


def _is_prime(n):
    if any(n % p == 0 for p in SMALL_PRIMES):
        return False
    odd, twos = n - 1, 0
    while not odd & 1:
        odd, twos = odd >> 1, twos + 1
    for _ in range(40):
        x = pow(secrets.randbelow(n - 3) + 2, odd, n)
        if x in (1, n - 1):
            continue
        for _ in range(twos - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime(bits):
    while True:
        n = secrets.randbits(bits) | 3 << bits - 2 | 1  # the product of two has all the bits
        if n % 65537 != 1 and _is_prime(n):
            return n


# ---- DER, the format of keys and certificates

def _item(tag, *parts):
    data = b"".join(parts)
    size = len(data)
    if size < 128:
        return bytes([tag, size]) + data
    length = size.to_bytes((size.bit_length() + 7) // 8, "big")
    return bytes([tag, 128 | len(length)]) + length + data


def _number(n):
    return _item(2, n.to_bytes(n.bit_length() // 8 + 1, "big"))


def _list(*parts):
    return _item(0x30, *parts)


def _id(text):
    first, second, *rest = map(int, text.split("."))
    data = bytes([first * 40 + second])
    for n in rest:
        part = [n & 127]
        while n := n >> 7:
            part.insert(0, n & 127 | 128)
        data += bytes(part)
    return _item(6, data)


def _bits(data):
    return _item(3, b"\0", data)


def _pem(kind, data):
    text = base64.b64encode(data).decode()
    lines = "\n".join(text[i:i + 64] for i in range(0, len(text), 64))
    return f"-----BEGIN {kind}-----\n{lines}\n-----END {kind}-----\n"


def make(address):
    """(private key and certificate) for this IP address, as the text of a .pem file."""
    p, q, e = _prime(1024), _prime(1024), 65537
    while p == q:
        q = _prime(1024)
    n, d = p * q, pow(e, -1, (p - 1) * (q - 1))
    key = _list(*map(_number, (0, n, e, d, p, q, d % (p - 1), d % (q - 1), pow(q, -1, p))))

    empty = _item(5)
    signature_kind = _list(_id("1.2.840.113549.1.1.11"), empty)  # SHA-256 with RSA
    name = _list(_item(0x31, _list(_id("2.5.4.3"), _item(12, b"BiByCam"))))
    now = datetime.now(timezone.utc)
    dates = _list(*(_item(0x17, f"{t:%y%m%d%H%M%S}Z".encode()) for t in (
        now - timedelta(days=1), now + timedelta(days=DAYS))))
    public = _list(_list(_id("1.2.840.113549.1.1.1"), empty), _bits(_list(_number(n), _number(e))))
    extensions = _item(0xA3, _list(
        _list(_id("2.5.29.17"), _item(4, _list(_item(0x87, ipaddress.ip_address(address).packed)))),
        _list(_id("2.5.29.37"), _item(4, _list(_id("1.3.6.1.5.5.7.3.1"))))))  # only for a server
    body = _list(_item(0xA0, _number(2)), _number(secrets.randbits(120) | 1 << 120), signature_kind,
                 name, dates, name, public, extensions)
    digest = _list(_list(_id("2.16.840.1.101.3.4.2.1"), empty), _item(4, hashlib.sha256(body).digest()))
    padded = b"\0\1" + b"\xff" * (256 - 3 - len(digest)) + b"\0" + digest
    signed = pow(int.from_bytes(padded, "big"), d, n).to_bytes(256, "big")
    return _pem("RSA PRIVATE KEY", key) + _pem("CERTIFICATE", _list(body, signature_kind, _bits(signed)))


def context(file, address):
    """What the server needs to use the certificate. Makes another if the address changed or it is old."""
    note = file.with_suffix(".txt")  # address and day of the certificate
    try:
        saved, made = note.read_text("utf-8").split()
        age = datetime.now(timezone.utc) - datetime.fromisoformat(made)
        good = saved == address and timedelta(0) <= age < timedelta(days=DAYS - 60)
    except (OSError, ValueError):
        good = False
    for again in (not good, True):
        if again:
            file.unlink(missing_ok=True)
            with open(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="ascii") as f:
                f.write(make(address))
            note.write_text(f"{address} {datetime.now(timezone.utc).isoformat()}", "utf-8")
        try:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(file)
            return ctx
        except (OSError, ssl.SSLError):
            if again:
                raise
