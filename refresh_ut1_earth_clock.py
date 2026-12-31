#!/usr/bin/env python3
"""refresh_clock.py - perbarui UT1-UTC dan gerak kutub x, y di index.html dari IERS Bulletin A.
Boleh dijalankan berulang. Bila unduhan gagal, simpan ser7.dat sebagai ser7_baru.dat di folder ini."""
import os, re, shutil, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(HERE, "index.html")
LOCAL = os.path.join(HERE, "ser7_baru.dat")
URL = "https://maia.usno.navy.mil/ser7/ser7.dat"

def stop(msg):
    sys.exit("BERHENTI, HTML tidak diubah: " + msg)

def parse(text):
    head = re.search(r"^\s*(\d{1,2} [A-Z][a-z]+ \d{4})\s+Vol\.\s+(\w+)\s+No\.\s+(\d+)", text, re.M)
    a = text.find("COMBINED EARTH ORIENTATION")
    b = text.find("CELESTIAL POLE OFFSET", a)
    if not head or a < 0 or b < 0:
        stop("format ser7.dat tidak dikenali")
    n = r"\s+(-?\d*\.\d+)"
    observed = re.compile(r"^\s*\d\d\s+\d{1,2}\s+\d{1,2}\s+(\d{5})" + n * 6 + r"\s*$")
    predicted = re.compile(r"^\s*\d{4}\s+\d{1,2}\s+\d{1,2}\s+(\d{5})" + n * 3 + r"\s*$")
    rows = {}
    for line in text[a:b].splitlines():
        m = observed.match(line)
        if m:
            v = m.groups()
            rows[int(v[0])] = (float(v[1]), float(v[3]), float(v[5]))
            continue
        m = predicted.match(line)
        if m:
            v = m.groups()
            rows[int(v[0])] = tuple(float(q) for q in v[1:])
    days = sorted(rows)
    if len(days) < 300 or days[-1] - days[0] != len(days) - 1:
        stop("data tidak lengkap (%d hari)" % len(days))
    if any(abs(q) >= 1 for r in rows.values() for q in r):
        stop("nilai di luar batas wajar")
    return rows, "%s, Vol. %s No. %s" % head.groups()

def merge(old0, old, new):
    """gabungkan: hari lama dipertahankan bila bersambung dengan data baru"""
    d = {old0 + i: v for i, v in enumerate(old)} if old and min(new) <= old0 + len(old) else {}
    d.update(new)
    start = min(d)
    return start, [d[k] for k in range(start, max(d) + 1)]

def main():
    if not os.path.exists(HTML):
        stop("index.html tidak ada di folder ini")
    with open(HTML, encoding="utf-8", newline="") as f:
        s = f.read()
    ut = re.findall(r"const UT1=\[([-\d,]+)\],UT0=(\d+),", s)
    pl = re.findall(r"/\*POLE\*/const XY0=(\d+),XP=\[([-\d,]*)\],YP=\[([-\d,]*)\];/\*/POLE\*/", s)
    bull = re.findall(r'<span id="bull">([^<]*)</span>', s)
    if len(ut) != 1 or len(pl) != 1 or len(bull) != 1:
        stop("penanda data tidak ditemukan tepat satu kali")
    ints = lambda t: [int(v) for v in t.split(",")] if t else []
    if os.path.exists(LOCAL):
        print("Memakai ser7_baru.dat (hapus setelah dipakai)")
        with open(LOCAL, encoding="latin-1") as f:
            text = f.read()
    else:
        try:
            req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
            text = urllib.request.urlopen(req, timeout=60).read().decode("latin-1")
        except Exception as e:
            stop("unduhan gagal (%s). Simpan ser7.dat sebagai ser7_baru.dat di folder ini." % e)
    rows, label = parse(text)
    u0, u = int(ut[0][1]), ints(ut[0][0])
    x0, x, y = int(pl[0][0]), ints(pl[0][1]), ints(pl[0][2])
    if max(rows) < u0 + len(u) - 1:
        stop("berkas ini lebih lama daripada tabel di HTML (%s)" % label)
    nu0, nu = merge(u0, u, {k: round(v[2] * 1e5) for k, v in rows.items()})
    nx0, nx = merge(x0, x, {k: round(v[0] * 1e4) for k, v in rows.items()})
    _, ny = merge(x0, y, {k: round(v[1] * 1e4) for k, v in rows.items()})
    if (nu0, nu, nx0, nx, ny) == (u0, u, x0, x, y):
        print("Belum ada data baru (%s). HTML tidak diubah." % label)
        return
    j = lambda a: ",".join(map(str, a))
    s = re.sub(r"const UT1=\[[-\d,]+\],UT0=\d+,", lambda m: "const UT1=[%s],UT0=%d," % (j(nu), nu0), s)
    s = re.sub(r"/\*POLE\*/.*?/\*/POLE\*/",
               lambda m: "/*POLE*/const XY0=%d,XP=[%s],YP=[%s];/*/POLE*/" % (nx0, j(nx), j(ny)), s)
    s = re.sub(r'<span id="bull">[^<]*</span>', lambda m: '<span id="bull">%s</span>' % label, s)
    shutil.copy2(HTML, HTML + ".bak")
    with open(HTML, "w", encoding="utf-8", newline="") as f:
        f.write(s)
    print("Selesai: Bulletin A", label)
    print("UT1: MJD %d s.d. %d; x, y: MJD %d s.d. %d" % (nu0, nu0 + len(nu) - 1, nx0, nx0 + len(nx) - 1))

if __name__ == "__main__":
    main()
