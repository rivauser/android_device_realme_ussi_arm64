#!/usr/bin/env python3
"""Merge a TWRP-built vendor_boot.img (header v4) with the STOCK vendor ramdisk.

Result: platform fragment (type 1) = stock ramdisk (modules, first-stage init),
        recovery fragment (type 2)  = TWRP recovery ramdisk from the build.
Header, cmdline, DTB and bootconfig come from the stock image.
"""
import argparse, os, struct, subprocess, sys

PS = 4096
HDR = 2128
ENTRY = 108
TYPE_PLATFORM, TYPE_RECOVERY = 1, 2


def up(x):
    return (x + PS - 1) // PS * PS


def parse(d):
    assert d[:8] == b'VNDRBOOT', 'not a vendor_boot image'
    ver, page = struct.unpack('<II', d[8:16])
    assert ver == 4, 'header version %d, need 4' % ver
    assert page == PS
    rsz = struct.unpack('<I', d[24:28])[0]
    hsz, dtbsz = struct.unpack('<II', d[2096:2104])
    tsz, tn, te, bcsz = struct.unpack('<IIII', d[2112:2128])
    assert te == ENTRY
    o = up(hsz)
    rd = d[o:o + rsz]
    o += up(rsz) + up(dtbsz)
    frags = []
    for i in range(tn):
        b = o + i * te
        sz, off, typ = struct.unpack('<III', d[b:b + 12])
        frags.append((typ, rd[off:off + sz]))
    return frags


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--stock-dir')
    a.add_argument('--twrp')
    a.add_argument('--out', required=True)
    a.add_argument('--partition-size', type=int, default=104857600)
    a.add_argument('--avbtool', default='')
    a.add_argument('--no-recovery', action='store_true')
    a.add_argument('--extract-recovery-from', metavar='VENDOR_BOOT')
    x = a.parse_args()

    if x.extract_recovery_from:
        recs = [b for t, b in parse(open(x.extract_recovery_from, 'rb').read())
                if t == TYPE_RECOVERY]
        assert len(recs) == 1, 'expected exactly one recovery ramdisk fragment'
        with open(x.out, 'wb') as f:
            f.write(recs[0])
        print('extracted recovery ramdisk:', len(recs[0]), 'bytes')
        return

    if not x.stock_dir or not x.twrp:
        a.error('--stock-dir and --twrp are required unless extracting a recovery ramdisk')

    S = lambda n: open(os.path.join(x.stock_dir, n), 'rb').read()
    header, plat, dtb, bc = S('header.bin'), S('ramdisk_platform.lz4'), S('dtb.bin'), S('bootconfig.bin')

    if x.no_recovery:
        rec = b''
    else:
        frags = parse(open(x.twrp, 'rb').read())
        print('TWRP image fragments:', [(t, len(b)) for t, b in frags])
        recs = [b for t, b in frags if t == TYPE_RECOVERY]
        if recs:
            rec = recs[0]
        else:
            # no explicit recovery fragment: whole ramdisk of the build is the TWRP ramdisk
            rec = b''.join(b for t, b in frags)
        assert len(rec) > 0, 'empty recovery ramdisk'

    entries = [(len(plat), 0, TYPE_PLATFORM, b'platform')]
    body = plat
    if rec:
        entries.append((len(rec), len(plat), TYPE_RECOVERY, b'recovery'))
        body += rec
    table = b''
    for sz, off, typ, nm in entries:
        table += struct.pack('<III', sz, off, typ) + nm.ljust(32, b'\0') + b'\0' * 64
    assert len(table) == ENTRY * len(entries)

    h = bytearray(header)
    struct.pack_into('<I', h, 24, len(body))                  # vendor_ramdisk_size
    struct.pack_into('<IIII', h, 2112, len(table), len(entries), ENTRY, len(bc))

    img = bytearray(h).ljust(up(HDR), b'\0')
    img += body.ljust(up(len(body)), b'\0')
    img += dtb.ljust(up(len(dtb)), b'\0')
    img += table.ljust(up(len(table)), b'\0')
    img += bc.ljust(up(len(bc)), b'\0')
    assert len(img) < x.partition_size - 4096, 'image larger than partition'
    open(x.out, 'wb').write(img)

    if x.avbtool and os.path.exists(x.avbtool):
        subprocess.check_call([sys.executable, x.avbtool, 'add_hash_footer', '--image', x.out,
                               '--partition_size', str(x.partition_size),
                               '--partition_name', 'vendor_boot', '--algorithm', 'NONE'])
    else:
        with open(x.out, 'ab') as f:
            f.write(b'\0' * (x.partition_size - len(img)))
        print('avbtool not found: padded without AVB footer')
    print('wrote', x.out, os.path.getsize(x.out), 'bytes')


if __name__ == '__main__':
    main()
