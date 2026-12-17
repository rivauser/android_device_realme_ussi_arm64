#!/usr/bin/env python3
"""Build a vendor_boot.img that is the STOCK image with only the recovery program swapped for TWRP.

Why: on this device the stock vendor ramdisk *is* the stock recovery. A normal boot runs
init_boot's /init over it, a recovery boot runs the vendor ramdisk alone. Overlaying a whole
second TWRP ramdisk changes init/libs/props for BOTH boots. Here we keep every stock file and
only add:
  /system/bin/twrp_recovery        TWRP's recovery binary
  /system/lib64/twrp/*.so          TWRP's own shared libraries (private dir, stock libs untouched)
  /system/bin/recovery             tiny wrapper that runs twrp_recovery with those libs
  /twres/**                        TWRP theme and resources
  /system/etc/twrp.flags, /system/etc/recovery.fstab, /odm/firmware/*   from the TWRP build
"""
import argparse, gzip, os, struct, subprocess, sys, tempfile

PS, HDR, ENTRY = 4096, 2128, 108
WRAPPER = (b'#!/system/bin/sh\n'
           b'export LD_LIBRARY_PATH=/system/lib64/twrp:/system/lib64\n'
           b'exec /system/bin/twrp_recovery "$@"\n')


# Bionic core. These MUST come from the stock (Android 15) ramdisk, because the stock
# /system/bin/linker64 is kept and is tightly coupled to the libc it ships with. TWRP is built
# from an older tree (12.1); putting its libc/libm/libdl in the private lib dir (first in
# LD_LIBRARY_PATH) makes the Android 15 linker load a mismatched libc -> recovery crashes at start.
BIONIC_LIBS = {'libc.so', 'libm.so', 'libdl.so', 'libdl_android.so', 'ld-android.so'}


def elf_needed(data):
    """Return DT_NEEDED names of an ELF64 little-endian file (empty list if not ELF64)."""
    if data[:4] != b'\x7fELF' or data[4] != 2:
        return []
    phoff = struct.unpack_from('<Q', data, 0x20)[0]
    phentsize, phnum = struct.unpack_from('<HH', data, 0x36)
    loads, dyn = [], None
    for i in range(phnum):
        t, _, off, va, _, fsz, _, _ = struct.unpack_from('<IIQQQQQQ', data, phoff + i * phentsize)
        if t == 1: loads.append((va, off, fsz))
        elif t == 2: dyn = (off, fsz)
    if dyn is None:
        return []
    def v2o(v):
        for va, off, fsz in loads:
            if va <= v < va + fsz: return off + v - va
        return None
    needed, strtab = [], None
    for o in range(dyn[0], dyn[0] + dyn[1], 16):
        tag, val = struct.unpack_from('<qQ', data, o)
        if tag == 0: break
        if tag == 1: needed.append(val)
        elif tag == 5: strtab = v2o(val)
    if strtab is None:
        return []
    return [data[strtab + n:data.index(b'\0', strtab + n)].decode() for n in needed]


def up(x):
    return (x + PS - 1) // PS * PS


# ---------- LZ4 legacy ----------
def lz4_block_decode(src):
    out = bytearray(); i = 0; n = len(src)
    while i < n:
        t = src[i]; i += 1
        l = t >> 4
        if l == 15:
            while True:
                b = src[i]; i += 1; l += b
                if b != 255: break
        out += src[i:i + l]; i += l
        if i >= n: break
        off = src[i] | (src[i + 1] << 8); i += 2
        m = t & 15
        if m == 15:
            while True:
                b = src[i]; i += 1; m += b
                if b != 255: break
        m += 4
        s = len(out) - off
        if off >= m: out += out[s:s + m]
        else:
            for k in range(m): out.append(out[s + k])
    return bytes(out)


def lz4_legacy_decode(d):
    assert d[:4] == b'\x02\x21\x4c\x18'
    i = 4; res = []
    while i + 4 <= len(d):
        sz = struct.unpack('<I', d[i:i + 4])[0]; i += 4
        if sz == 0x184C2102: continue
        res.append(lz4_block_decode(d[i:i + sz])); i += sz
    return b''.join(res)


def decompress(d):
    if d[:4] == b'\x02\x21\x4c\x18': return lz4_legacy_decode(d)
    if d[:2] == b'\x1f\x8b': return gzip.decompress(d)
    if d[:6] == b'070701': return d
    raise SystemExit('unknown ramdisk compression %r' % d[:4])


def lz4_legacy_encode(cpio):
    exe = subprocess.run(['which', 'lz4'], capture_output=True, text=True).stdout.strip()
    if exe:
        with tempfile.TemporaryDirectory() as t:
            a, b = os.path.join(t, 'a'), os.path.join(t, 'b')
            open(a, 'wb').write(cpio)
            subprocess.check_call([exe, '-l', '-9', '-f', '-q', a, b])
            return open(b, 'rb').read()
    print('WARNING: lz4 binary not found, writing UNCOMPRESSED lz4 blocks (large image)', file=sys.stderr)
    out = bytearray(b'\x02\x21\x4c\x18'); B = 8 * 1024 * 1024
    for o in range(0, len(cpio), B):
        chunk = cpio[o:o + B]; n = len(chunk)
        blk = bytearray()
        if n >= 15:
            blk.append(0xF0); r = n - 15
            while r >= 255: blk.append(255); r -= 255
            blk.append(r)
        else:
            blk.append(n << 4)
        blk += chunk
        out += struct.pack('<I', len(blk)) + blk
    return bytes(out)


# ---------- cpio newc ----------
class Ent:
    __slots__ = ('mode', 'uid', 'gid', 'mtime', 'data', 'dmaj', 'dmin', 'rmaj', 'rmin')


def cpio_parse(d):
    ents = {}; order = []; p = 0
    while True:
        assert d[p:p + 6] == b'070701', 'bad cpio'
        f = [int(d[p + 6 + 8 * k:p + 14 + 8 * k], 16) for k in range(13)]
        ino, mode, uid, gid, nlink, mtime, fs, dmaj, dmin, rmaj, rmin, ns, _ = f
        nm = d[p + 110:p + 110 + ns - 1].decode()
        j = (p + 110 + ns + 3) & ~3
        if nm == 'TRAILER!!!': break
        e = Ent(); e.mode, e.uid, e.gid, e.mtime = mode, uid, gid, mtime
        e.dmaj, e.dmin, e.rmaj, e.rmin = dmaj, dmin, rmaj, rmin
        e.data = d[j:j + fs]
        assert not (nlink > 1 and fs == 0 and mode & 0o170000 == 0o100000), 'hardlink in cpio: %s' % nm
        ents[nm] = e; order.append(nm)
        p = (j + fs + 3) & ~3
    return ents, order


def cpio_write(ents, order):
    out = bytearray(); ino = 1
    def one(nm, e):
        nonlocal ino
        nb = nm.encode() + b'\0'
        h = b'070701' + b''.join(b'%08X' % v for v in (
            ino, e.mode, e.uid, e.gid, 1, e.mtime, len(e.data), e.dmaj, e.dmin, e.rmaj, e.rmin, len(nb), 0))
        ino += 1
        out.extend(h + nb); out.extend(b'\0' * (-len(out) % 4))
        out.extend(e.data); out.extend(b'\0' * (-len(out) % 4))
    for nm in order: one(nm, ents[nm])
    t = Ent(); t.mode = t.uid = t.gid = t.mtime = t.dmaj = t.dmin = t.rmaj = t.rmin = 0; t.data = b''
    one('TRAILER!!!', t)
    out.extend(b'\0' * (-len(out) % 512))
    return bytes(out)


def mk(mode, data=b'', ref=None):
    e = Ent(); e.mode = mode; e.uid = e.gid = 0
    e.mtime = ref.mtime if ref else 0
    e.dmaj = e.dmin = e.rmaj = e.rmin = 0; e.data = data
    return e


def ensure_dirs(ents, order, path):
    parts = path.split('/')[:-1]
    for k in range(1, len(parts) + 1):
        d = '/'.join(parts[:k])
        if d and d not in ents:
            ents[d] = mk(0o040755); order.append(d)


def _put(ents, order, name, e):
    ensure_dirs(ents, order, name)
    if name not in ents: order.append(name)
    ents[name] = e


# ---------- vendor_boot v4 ----------
def parse_vendor_boot(d):
    assert d[:8] == b'VNDRBOOT' and struct.unpack('<I', d[8:12])[0] == 4
    rsz = struct.unpack('<I', d[24:28])[0]
    hsz, dtbsz = struct.unpack('<II', d[2096:2104])
    tsz, tn, te, bcsz = struct.unpack('<IIII', d[2112:2128])
    o = up(hsz); rd = d[o:o + rsz]; o += up(rsz) + up(dtbsz)
    fr = []
    for i in range(tn):
        sz, off, typ = struct.unpack('<III', d[o + i * te:o + i * te + 12])
        fr.append((typ, rd[off:off + sz]))
    return fr


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--stock-dir', required=True)
    a.add_argument('--twrp', required=True, help='vendor_boot.img produced by the TWRP build')
    a.add_argument('--out', required=True)
    a.add_argument('--partition-size', type=int, default=104857600)
    a.add_argument('--avbtool', default='')
    a.add_argument('--identity', action='store_true',
                   help='diagnostic: re-encode the stock ramdisk unchanged (no TWRP files)')
    x = a.parse_args()
    S = lambda n: open(os.path.join(x.stock_dir, n), 'rb').read()
    header, plat, dtb, table, bc = (S('header.bin'), S('ramdisk_platform.lz4'), S('dtb.bin'),
                                    S('ramdisk_table.bin'), S('bootconfig.bin'))

    frags = parse_vendor_boot(open(x.twrp, 'rb').read())
    print('TWRP fragments:', [(t, len(b)) for t, b in frags])
    rec = [b for t, b in frags if t == 2] or [b for t, b in frags]
    twrp, _ = cpio_parse(b''.join(decompress(b) for b in rec)) if len(rec) == 1 else (None, None)
    if twrp is None:
        twrp = {}
        for b in rec: twrp.update(cpio_parse(decompress(b))[0])
    stock, order = cpio_parse(decompress(plat))
    add, add_order = {}, []
    def put(ents, order_, name, e):   # record everything we add/override in 'add'
        _put(ents, order_, name, e); _put(add, add_order, name, e)
    print('stock entries:', len(stock), ' twrp entries:', len(twrp))

    if x.identity:
        twrp = {}
        print('IDENTITY mode: stock ramdisk only, nothing added')
    else:
        tbin = twrp.get('system/bin/recovery')
        assert tbin is not None and len(tbin.data) > 100000, 'TWRP recovery binary not found in build'
        put(stock, order, 'system/bin/twrp_recovery', mk(0o100755, tbin.data, stock.get('system/bin/recovery')))
        ref = stock['system/bin/recovery']
        put(stock, order, 'system/bin/recovery', mk(0o100755, WRAPPER, ref))

    nlib = 0
    for nm, e in sorted(twrp.items()):
        if e.mode & 0o170000 != 0o100000 and e.mode & 0o170000 != 0o120000 and not nm.startswith('twres'):
            continue
        if nm.startswith('system/lib64/') and nm.endswith('.so') and nm.count('/') == 2 \
                and nm.split('/')[-1] in BIONIC_LIBS:
            print('skipping TWRP bionic lib (stock one is used):', nm)
        elif nm.startswith('system/lib64/') and nm.endswith('.so') and nm.count('/') == 2:
            put(stock, order, 'system/lib64/twrp/' + nm.split('/')[-1], e); nlib += 1
        elif nm.startswith('twres'):
            put(stock, order, nm, e)
        elif nm in ('system/etc/twrp.flags', 'system/etc/recovery.fstab') or nm.startswith('odm/firmware/'):
            put(stock, order, nm, e)
        elif nm.startswith('system/bin/') and nm.count('/') == 2 and nm not in stock \
                and nm != 'system/bin/recovery' and e.mode & 0o170000 == 0o100000:
            put(stock, order, nm, e)
    print('added libs:', nlib, ' twres entries:', sum(1 for n in stock if n.startswith('twres')))

    if not x.identity:
        have = {n.split('/')[-1] for n in stock
                if n.startswith(('system/lib64/', 'apex/')) and n.endswith('.so')}
        for nm in sorted(n for n in stock if n.startswith('system/bin/twrp_recovery')):
            miss = [l for l in elf_needed(stock[nm].data) if l not in have]
            print('%s needs %d libs, missing: %s' % (nm, len(elf_needed(stock[nm].data)), miss or 'none'))
            if miss:
                print('WARNING: unresolved dependencies above will make recovery fail to start', file=sys.stderr)

    # The stock platform fragment is kept BYTE-IDENTICAL (no re-encoding). TWRP's files go into a second,
    # small fragment (type 2 = recovery) that is unpacked after it and only adds files / replaces
    # system/bin/recovery with the wrapper.
    frag_list = [(plat, 1, b'platform')]
    if add:
        rec_c = lz4_legacy_encode(cpio_write(add, add_order))
        print('TWRP fragment: %d entries, compressed %d bytes; stock fragment kept as is (%d bytes)'
              % (len(add), len(rec_c), len(plat)))
        frag_list.append((rec_c, 2, b'recovery'))
    body = b''.join(f for f, _, _ in frag_list)
    tab = b''; off = 0
    for f, typ, nm in frag_list:
        if typ == 1:   # keep the stock table entry (name, board ids) as it was
            tab += struct.pack('<III', len(f), off, 1) + table[12:108]
        else:
            tab += struct.pack('<III', len(f), off, typ) + nm.ljust(32, b'\0') + b'\0' * 64
        off += len(f)
    h = bytearray(header)
    struct.pack_into('<I', h, 24, len(body))
    struct.pack_into('<IIII', h, 2112, len(tab), len(frag_list), 108, len(bc))
    img = bytes(h).ljust(up(HDR), b'\0')
    img += body.ljust(up(len(body)), b'\0') + dtb.ljust(up(len(dtb)), b'\0')
    img += tab.ljust(up(len(tab)), b'\0') + bc.ljust(up(len(bc)), b'\0')
    assert len(img) < x.partition_size - PS, 'image does not fit the partition'
    open(x.out, 'wb').write(img)
    if x.avbtool and os.path.exists(x.avbtool):
        subprocess.check_call([sys.executable, x.avbtool, 'add_hash_footer', '--image', x.out,
                               '--partition_size', str(x.partition_size),
                               '--partition_name', 'vendor_boot', '--algorithm', 'NONE'])
    else:
        with open(x.out, 'ab') as f: f.write(b'\0' * (x.partition_size - len(img)))
        print('avbtool not found: padded without AVB footer')
    print('wrote', x.out, os.path.getsize(x.out), 'bytes')


if __name__ == '__main__':
    main()
