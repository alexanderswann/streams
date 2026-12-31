#!/usr/bin/env python3
"""Compare what rsync put on the external drive with the originals, by content, and copy damaged files again.

macOS's own rsync wrote zeros over the end of 360 files on the exFAT drive (Dec 29-30, 2026): right size, right date, so
rsync itself never looks at them again. Every one was over 1.5 MB, with 32 to 128 KB beyond its last full 512 KB.
A file with the same size and date on both sides must have the same content. By default the last 1 MB of each file is
compared (all of a smaller file); --full compares everything (168 GB: 6 minutes on the X10, over an hour on the Extreme).
A damaged file is copied again beside the old one, forced onto the drive, read back past the cache and only then takes its
place. Nothing else is written, and nothing is deleted.

    python3 -I tools/overview/check_backup.py <original folder> <copy on the drive> [--full] [--dry-run]

Exit 0: all right, or repaired. 1: a file stays wrong or can't be read. 2: the drive went away.
"""
import fcntl
import hashlib
import os
import sys

TAIL = 1 << 20
STEP = 1 << 22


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
    with opened(src) as f, open(part, "wb") as w:
        while b := f.read(STEP):
            h.update(b)
            w.write(b)
        w.flush()
        fcntl.fcntl(w.fileno(), fcntl.F_FULLFSYNC) if hasattr(fcntl, "F_FULLFSYNC") else os.fsync(w.fileno())
    now = os.stat(src)
    if (now.st_size, now.st_mtime_ns) != (st.st_size, st.st_mtime_ns) or sha(part) != h.hexdigest():
        os.remove(part)
        return False
    os.utime(part, ns=(st.st_mtime_ns, st.st_mtime_ns))
    os.replace(part, dst)
    return True


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    full, dry = "--full" in sys.argv, "--dry-run" in sys.argv
    if len(args) != 2 or not all(os.path.isdir(a) for a in args):
        sys.exit("usage: check_backup.py <original folder> <copy on the drive> [--full] [--dry-run]")
    src, dst = (a.rstrip("/") for a in args)
    dev = os.stat(dst).st_dev

    def gone():
        try:
            return os.stat(dst).st_dev != dev
        except OSError:
            return True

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
