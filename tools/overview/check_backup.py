#!/usr/bin/env python3
"""Copy big files onto the external drive by our own checked copy, and compare a backup with the originals by content.

macOS's own rsync wrote zeros over the end of 387 files on the exFAT drive (Dec 29-31, 2026): right size, right date, so
rsync itself never looks at them again. Every one was over 1.5 MB. A check right after the copying passed 13 of them
that a later reading found damaged, so (1) rsync gets no file over 1 MB any more (--max-size), and (2) the check comes last and first
drops what macOS still holds of a file in memory, so that it reads the drive.

Every copy made here is written past the memory cache beside the old file, forced onto the drive, read back, compared by
sha256, and only then takes its place. Nothing is deleted.

    python3 -I tools/overview/check_backup.py <original folder> <copy on the drive> [--full] [--dry-run]
        a file with the same size and date on both sides must have the same content; compares the last 1 MB of each file
        (--full: everything; 174 GB took 6 minutes on the X10), copies a damaged one again
    python3 -I tools/overview/check_backup.py <original folder> <copy on the drive> --big <list> [--stop-gb N]
        copies the files over 1 MB that <list>, the output of "rsync -n -i" with the same options, names as to be copied

Exit 0: all right, or repaired. 1: a file stays wrong or can't be read. 2: the drive went away. 99: the drive is low.
"""
import ctypes
import fcntl
import hashlib
import mmap
import os
import re
import shutil
import sys

TAIL = 1 << 20
STEP = 1 << 22
BIG = 1 << 20


def drop(p):
    """what macOS holds of the file in memory goes (unwritten parts go to the drive first): the next read is the drive's"""
    n = os.path.getsize(p)
    if sys.platform != "darwin" or not n:
        return
    c = ctypes.CDLL(None, use_errno=True)
    c.mmap.restype = ctypes.c_void_p
    c.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_longlong]
    c.msync.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
    c.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    fd = os.open(p, os.O_RDONLY)
    try:
        a = c.mmap(None, n, mmap.PROT_READ, mmap.MAP_SHARED, fd, 0)
        if a in (None, ctypes.c_void_p(-1).value):
            raise OSError(ctypes.get_errno(), "mmap", p)
        bad = c.msync(a, n, 0x10 | 0x2)              # MS_SYNC | MS_INVALIDATE
        e = ctypes.get_errno()
        c.munmap(a, n)
        if bad:
            raise OSError(e, "msync", p)
    finally:
        os.close(fd)


def opened(p):
    fd = os.open(p, os.O_RDONLY)
    if hasattr(fcntl, "F_NOCACHE"):
        fcntl.fcntl(fd, fcntl.F_NOCACHE, 1)        # from the drive, not from memory
    return os.fdopen(fd, "rb", buffering=0)


def same(a, b, start):
    with opened(a) as x, opened(b) as y:
        x.seek(start)
        y.seek(start)
        while True:
            p, q = x.read(STEP), y.read(STEP)
            if p != q:
                return False
            if not p:
                return True


def sha(p):
    h = hashlib.sha256()
    with opened(p) as f:
        while b := f.read(STEP):
            h.update(b)
    return h.hexdigest()


def again(src, dst):
    """a new checked copy in place of dst; True when it is right"""
    st, part, h = os.stat(src), dst + ".repair-part", hashlib.sha256()
    try:
        with opened(src) as f, open(part, "wb", buffering=0) as w:
            if hasattr(fcntl, "F_NOCACHE"):
                fcntl.fcntl(w.fileno(), fcntl.F_NOCACHE, 1)
            while b := f.read(STEP):
                h.update(b)
                v = memoryview(b)
                while v:
                    v = v[w.write(v):]
            fcntl.fcntl(w.fileno(), fcntl.F_FULLFSYNC) if hasattr(fcntl, "F_FULLFSYNC") else os.fsync(w.fileno())
        drop(part)
        now = os.stat(src)
        if (now.st_size, now.st_mtime_ns) != (st.st_size, st.st_mtime_ns) or sha(part) != h.hexdigest():
            os.remove(part)
            return False
    except BaseException:
        if os.path.exists(part):
            os.remove(part)                        # ours, and not finished
        raise
    os.utime(part, ns=(st.st_mtime_ns, st.st_mtime_ns))
    os.replace(part, dst)
    side = os.path.join(os.path.dirname(dst), "._" + os.path.basename(dst))
    try:                                           # macOS's companion file, 1 MB on the drive (strip_appledouble.py)
        with open(side, "rb") as f:
            ours = f.read(4) == b"\x00\x05\x16\x07"
        if ours:
            os.remove(side)
    except OSError:
        pass
    return True


def big(src, dst, listed, stop_gb, gone):
    """the files over 1 MB that rsync would copy; rsync itself runs with --max-size and never touches them"""
    n = size = left = 0
    with open(listed, "rb") as f:                  # rsync prints a special byte as \\#ooo (octal)
        names = [os.fsdecode(re.sub(rb"\\#([0-7]{3})", lambda m: bytes([int(m[1], 8)]), x.rstrip(b"\n").split(b" ", 1)[1]))
                 for x in f if x.startswith(b">f") and b" " in x]
    for k in names:
        o, p = os.path.join(src, k), os.path.join(dst, k)
        try:
            if os.path.islink(o) or not os.path.isfile(o) or os.path.getsize(o) <= BIG:
                continue
            z = os.path.getsize(o)
            if shutil.disk_usage(dst).free - z < stop_gb * (1 << 30):
                print(f"STOP: {k} would leave the drive under {stop_gb} GB free")
                return 99
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if any(again(o, p) for _ in range(3)):  # a file that is being written: up to three tries
                n += 1
                size += z
            else:
                left += 1
                print("NOT COPIED, changing all the time or read back wrong (its older copy stays):", k)
        except OSError as e:
            if gone():
                print("NOT COMPLETE: the external drive went away while copying", k)
                return 2
            left += 1
            print("NOT COPIED:", k, e)
    if n or left:
        print(f"big files: {n} copied and read back right ({size / 1e9:.2f} GB), {left} not copied")
    return 1 if left else 0


def main():
    args, opt = sys.argv[1:], {}
    for name in ("--big", "--stop-gb"):
        if name in args[:-1]:
            i = args.index(name)
            opt[name] = args[i + 1]
            del args[i:i + 2]
    full, dry = "--full" in args, "--dry-run" in args
    args = [a for a in args if not a.startswith("--")]
    if len(args) != 2 or not all(os.path.isdir(a) for a in args):
        sys.exit("usage: check_backup.py <original folder> <copy on the drive> [--full] [--dry-run] | --big <list>")
    src, dst = (a.rstrip("/") for a in args)
    dev = os.stat(dst).st_dev

    def gone():
        try:
            return os.stat(dst).st_dev != dev
        except OSError:
            return True

    if "--big" in opt:
        sys.exit(big(src, dst, opt["--big"], float(opt.get("--stop-gb", 10)), gone))
    looked = fixed = wrong = 0
    for dp, _, fn in os.walk(dst):
        for f in fn:
            if f.startswith("._") or f.endswith(".repair-part"):
                continue
            p = os.path.join(dp, f)
            o = src + p[len(dst):]
            try:
                if os.path.islink(o) or not os.path.isfile(o):
                    continue                       # only on the drive: not this check's business
                s, t = os.stat(o), os.stat(p)
                if s.st_size != t.st_size or abs(s.st_mtime - t.st_mtime) > 2.5:
                    continue                       # another version: rsync copies it next time
                looked += 1
                drop(p)
                if same(o, p, 0 if full else max(0, s.st_size - TAIL)):
                    continue
                if dry:
                    wrong += 1
                    print("damaged:", p)
                elif again(o, p):
                    fixed += 1
                    print("damaged, copied again and checked:", p)
                else:
                    wrong += 1
                    print("DAMAGED, not repaired:", p)
            except OSError as e:
                if gone():
                    print("NOT COMPLETE: the external drive went away during the content check")
                    sys.exit(2)
                wrong += 1
                print("can't be checked:", p, e)
    if gone():
        print("NOT COMPLETE: the external drive went away during the content check")
        sys.exit(2)
    print(f"content check of {dst}: {looked} files with the original's size and date compared"
          f" ({'all of each' if full else 'the last 1 MB of each'}), {fixed} damaged and copied again, {wrong} still wrong")
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
