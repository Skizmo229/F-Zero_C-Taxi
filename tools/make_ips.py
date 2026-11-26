"""An IPS patch from the original ROM to the built one, so the hack can be shared without the
ROM itself. Runs of one byte (the expanded ROM's empty space) go in as RLE records.

    python tools/make_ips.py            # out/F-Zero C-Taxi.sfc -> out/F-Zero C-Taxi.ips
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build  # noqa: E402

MAX = 0xFFFF


def records(old, new):
    """[(offset, bytes)] covering every byte that differs, and everything past the old end."""
    out, i, n = [], 0, len(new)
    while i < n:
        if i < len(old) and old[i] == new[i]:
            i += 1
            continue
        j = i
        while j < n and (j >= len(old) or old[j] != new[j] or (j + 1 < n and j + 1 >= len(old))):
            j += 1
            if j - i >= MAX:
                break
        # past the old end, write through to the end so the file reaches its full size
        out.append((i, bytes(new[i:j])))
        i = j
    return out


def ips(old, new):
    body = bytearray(b"PATCH")
    for off, data in records(old, new):
        p = 0
        while p < len(data):
            # an RLE record for runs of 16 or more of one byte, a plain one otherwise
            run = 1
            while p + run < len(data) and data[p + run] == data[p] and run < MAX:
                run += 1
            o = off + p
            assert o != 0x454F46, "offset reads as EOF"
            if run >= 16:
                body += o.to_bytes(3, "big") + b"\0\0" + run.to_bytes(2, "big") + data[p:p + 1]
                p += run
                continue
            q = p
            while q < len(data) and q - p < MAX:
                r = 1
                while q + r < len(data) and data[q + r] == data[q] and r < 16:
                    r += 1
                if r >= 16:
                    break
                q += r
            q = min(q, p + MAX)
            body += o.to_bytes(3, "big") + (q - p).to_bytes(2, "big") + data[p:q]
            p = q
    body += b"EOF"
    return bytes(body)


def apply_ips(old, patch):
    rom = bytearray(old)
    assert patch[:5] == b"PATCH"
    p = 5
    while patch[p:p + 3] != b"EOF":
        off = int.from_bytes(patch[p:p + 3], "big")
        size = int.from_bytes(patch[p + 3:p + 5], "big")
        p += 5
        if size == 0:
            run = int.from_bytes(patch[p:p + 2], "big")
            data = patch[p + 2:p + 3] * run
            p += 3
        else:
            data = patch[p:p + size]
            p += size
        if off + len(data) > len(rom):
            rom += b"\0" * (off + len(data) - len(rom))
        rom[off:off + len(data)] = data
    return bytes(rom)


def main():
    old = bytes(build.load_original())
    new = open(build.OUT, "rb").read()
    patch = ips(old, new)
    assert apply_ips(old, patch) == new, "patch doesn't reproduce the build"
    path = os.path.splitext(build.OUT)[0] + ".ips"
    with open(path, "wb") as f:
        f.write(patch)
    print(f"wrote {path} ({len(patch)} bytes; checked: it rebuilds the ROM exactly)")


if __name__ == "__main__":
    main()
