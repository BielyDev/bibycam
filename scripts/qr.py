# SPDX-License-Identifier: GPL-3.0-or-later
"""Make a QR code of a short text, such as the address of the page for the phone."""
import numpy as np

# version: (codewords, how many of them correct errors), in level L, the one for screens
SIZES = {1: (26, 7), 2: (44, 10), 3: (70, 15), 4: (100, 20), 5: (134, 26)}
MASKS = (lambda y, x: (y + x) % 2, lambda y, x: y % 2, lambda y, x: x % 3, lambda y, x: (y + x) % 3,
         lambda y, x: (y // 2 + x // 3) % 2, lambda y, x: y * x % 2 + y * x % 3,
         lambda y, x: (y * x % 2 + y * x % 3) % 2, lambda y, x: ((y + x) % 2 + y * x % 3) % 2)


def _times(a, b):
    """Product in the field used by the error correction."""
    r = 0
    while b:
        if b & 1:
            r ^= a
        a <<= 1
        if a & 256:
            a ^= 0x11D
        b >>= 1
    return r


def _correction(data, count):
    divisor, root = [1], 1
    for _ in range(count):
        divisor = [a ^ b for a, b in zip([*divisor, 0], [0, *(_times(n, root) for n in divisor)])]
        root = _times(root, 2)
    rest = [*data, *[0] * count]
    for i in range(len(data)):
        factor = rest[i]
        for j, n in enumerate(divisor):
            rest[i + j] ^= _times(n, factor)
    return rest[-count:]


def _codewords(text):
    data = text.encode()
    version = next(v for v, (total, extra) in SIZES.items() if len(data) + 2 <= total - extra)
    total, extra = SIZES[version]
    bits = "0100" + f"{len(data):08b}" + "".join(f"{b:08b}" for b in data) + "0000"
    words = [int(bits[i:i + 8], 2) for i in range(0, len(bits), 8)]
    words += [(0xEC, 0x11)[i % 2] for i in range(total - extra - len(words))]
    return version, words + _correction(words, extra)


def _format(mask):
    value = rest = (0b01 << 3 | mask) << 10  # 01: level L
    for shift in range(4, -1, -1):
        if rest >> shift + 10 & 1:
            rest ^= 0x537 << shift
    return (value | rest) ^ 0x5412


def _roughness(m):
    """How hard it is to read: long runs, squares of one color and too much of one color."""
    points = 0
    for lines in (m, m.T):
        for line in lines:
            ends = np.flatnonzero(np.diff(line, prepend=2, append=2))
            runs = np.diff(ends)
            points += int((runs[runs >= 5] - 2).sum())
    same = (m[1:, 1:] == m[:-1, 1:]) & (m[1:, 1:] == m[1:, :-1]) & (m[1:, 1:] == m[:-1, :-1])
    return points + 3 * int(same.sum()) + 10 * int(abs(m.mean() - 0.5) * 20)


def matrix(text):
    """Square array: 1 where it is dark. Needs a light margin of 4 around it."""
    version, words = _codewords(text)
    side = 17 + 4 * version
    m = np.zeros((side, side), np.int8)
    fixed = np.zeros((side, side), bool)

    def place(y, x, block):
        h, w = np.shape(block)
        m[y:y + h, x:x + w], fixed[y:y + h, x:x + w] = block, True

    ring = np.maximum(*np.abs(np.indices((9, 9)) - 4))
    finder = ((ring != 2) & (ring != 4)).astype(np.int8)
    place(0, 0, finder[1:, 1:])
    place(0, side - 8, finder[1:, :-1])
    place(side - 8, 0, finder[:-1, 1:])
    if version > 1:
        place(side - 9, side - 9, (ring[2:7, 2:7] != 1).astype(np.int8))
    line = (np.arange(8, side - 8) + 1) % 2
    place(6, 8, line[None])
    place(8, 6, line[:, None])
    fixed[:9, :9] = fixed[:9, -8:] = fixed[-8:, :9] = True  # where the format goes
    bits = [w >> n & 1 for w in words for n in range(7, -1, -1)]
    x, up, i = side - 1, True, 0
    while x > 0:
        if x == 6:
            x -= 1
        for y in range(side - 1, -1, -1) if up else range(side):
            for column in (x, x - 1):
                if not fixed[y, column]:
                    m[y, column] = bits[i] if i < len(bits) else 0
                    i += 1
        x, up = x - 2, not up
    y, x = np.indices(m.shape)
    options = []
    for n, mask in enumerate(MASKS):
        done = np.where(fixed, m, m ^ (mask(y, x) == 0))
        info = [_format(n) >> b & 1 for b in range(15)]
        first = [(b, 8) for b in (0, 1, 2, 3, 4, 5, 7, 8)] + [(8, 7)] + [(8, b) for b in (5, 4, 3, 2, 1, 0)]
        second = [(8, side - 1 - b) for b in range(8)] + [(side - 7 + b, 8) for b in range(7)]
        for places in (first, second):
            for bit, at in zip(info, places):
                done[at] = bit
        done[side - 8, 8] = 1
        options.append(done.astype(np.int8))
    return min(options, key=_roughness)
