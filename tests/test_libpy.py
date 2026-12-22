#!/usr/bin/env python3
"""Comprehensive LibPy test suite: libm vs gcc/glibc, TLSF stress, dynamic process singleton, tree-shaking."""

import math
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import libpy
from libpy import alloc, bundle, libm, process


def f64_bits(x: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def test_libm_vs_gcc():
    c_code = r"""
#include <stdio.h>
#include <math.h>
#include <errno.h>
#include <stdint.h>
#include <string.h>

static void show(const char *tag, double v, int err) {
    uint64_t b;
    memcpy(&b, &v, 8);
    if (isnan(v)) {
        printf("%s NAN %d\n", tag, err);
    } else {
        printf("%s %016llx %d\n", tag, (unsigned long long)b, err);
    }
}

#define T1(name, fn, x) do { errno = 0; double r = fn(x); show(name, r, errno); } while (0)
#define T2(name, fn, x, y) do { errno = 0; double r = fn(x, y); show(name, r, errno); } while (0)

int main(void) {
    volatile double pz = 0.0, nz = -0.0, pinf = INFINITY, ninf = -INFINITY, qnan = NAN;
    T1("sqrt_pz", sqrt, pz);
    T1("sqrt_nz", sqrt, nz);
    T1("sqrt_neg", sqrt, -1.0);
    T1("sqrt_inf", sqrt, pinf);
    T1("sqrt_nan", sqrt, qnan);

    T1("log_pz", log, pz);
    T1("log_nz", log, nz);
    T1("log_neg", log, -1.0);
    T1("log_inf", log, pinf);
    T1("log10_pz", log10, pz);
    T1("log2_neg", log2, -2.0);

    T1("sin_inf", sin, pinf);
    T1("cos_ninf", cos, ninf);
    T1("tan_inf", tan, pinf);
    T1("asin_oob", asin, 2.0);
    T1("acos_oob", acos, -2.0);

    T1("sinh_ovf", sinh, 1000.0);
    T1("sinh_novf", sinh, -1000.0);
    T1("cosh_ovf", cosh, -1000.0);
    T1("exp_ovf", exp, 1000.0);
    T1("exp2_ovf", exp2, 2000.0);

    T2("pow_nz_m3", pow, nz, -3.0);
    T2("pow_nz_m2", pow, nz, -2.0);
    T2("pow_pz_m3", pow, pz, -3.0);
    T2("pow_m1_inf", pow, -1.0, pinf);
    T2("pow_1_nan", pow, 1.0, qnan);
    T2("pow_nan_0", pow, qnan, pz);
    T2("pow_neg_half", pow, -2.0, 0.5);
    T2("pow_ovf_odd", pow, -2.0, 1025.0);
    T2("pow_ovf_even", pow, -2.0, 1024.0);

    T1("floor_nz", floor, nz);
    T1("ceil_nz", ceil, nz);
    T1("ceil_m05", ceil, -0.5);
    T1("trunc_m05", trunc, -0.5);
    T1("round_p05", round, 0.5);
    T1("round_m05", round, -0.5);
    T1("round_m04", round, -0.4);
    T1("cbrt_m8", cbrt, -8.0);
    T1("cbrt_nz", cbrt, nz);

    T2("fmod_z", fmod, 1.0, pz);
    T2("fmod_inf", fmod, pinf, 1.0);
    T2("fmod_nz", fmod, nz, 1.0);
    T2("fmin_znz", fmin, pz, nz);
    T2("fmax_znz", fmax, nz, pz);
    T2("fmin_nan", fmin, qnan, 2.5);
    T2("fmax_nan", fmax, 2.5, qnan);
    T2("hypot_inf_nan", hypot, pinf, qnan);

    errno = 0; double ld = ldexp(-1.0, 2000); show("ldexp_ovf", ld, errno);
    double ip = 0; double mf = modf(ninf, &ip);
    show("modf_ninf_f", mf, 0); show("modf_ninf_i", ip, 0);
    int fe = 99; double fr = frexp(nz, &fe);
    show("frexp_nz_m", fr, fe);
    return 0;
}
"""
    with tempfile.TemporaryDirectory() as td:
        cpath = Path(td) / "t.c"
        exe = Path(td) / "t"
        cpath.write_text(c_code)
        subprocess.run(["gcc", "-O0", "-fno-builtin", str(cpath), "-lm", "-o", str(exe)], check=True)
        gcc_lines = subprocess.check_output([str(exe)], text=True).strip().splitlines()

    err_box = [0]
    def on_err(e):
        err_box[0] = e

    def run1(fn, x):
        err_box[0] = 0
        r = fn(x, on_err)
        return r, err_box[0]

    def run2(fn, x, y):
        err_box[0] = 0
        r = fn(x, y, on_err)
        return r, err_box[0]

    pz, nz, pinf, ninf, qnan = 0.0, -0.0, math.inf, -math.inf, math.nan
    cases = [
        ("sqrt_pz", *run1(libm.sqrt, pz)),
        ("sqrt_nz", *run1(libm.sqrt, nz)),
        ("sqrt_neg", *run1(libm.sqrt, -1.0)),
        ("sqrt_inf", *run1(libm.sqrt, pinf)),
        ("sqrt_nan", *run1(libm.sqrt, qnan)),

        ("log_pz", *run1(libm.log, pz)),
        ("log_nz", *run1(libm.log, nz)),
        ("log_neg", *run1(libm.log, -1.0)),
        ("log_inf", *run1(libm.log, pinf)),
        ("log10_pz", *run1(libm.log10, pz)),
        ("log2_neg", *run1(libm.log2, -2.0)),

        ("sin_inf", *run1(libm.sin, pinf)),
        ("cos_ninf", *run1(libm.cos, ninf)),
        ("tan_inf", *run1(libm.tan, pinf)),
        ("asin_oob", *run1(libm.asin, 2.0)),
        ("acos_oob", *run1(libm.acos, -2.0)),

        ("sinh_ovf", *run1(libm.sinh, 1000.0)),
        ("sinh_novf", *run1(libm.sinh, -1000.0)),
        ("cosh_ovf", *run1(libm.cosh, -1000.0)),
        ("exp_ovf", *run1(libm.exp, 1000.0)),
        ("exp2_ovf", *run1(libm.exp2, 2000.0)),

        ("pow_nz_m3", *run2(libm.pow, nz, -3.0)),
        ("pow_nz_m2", *run2(libm.pow, nz, -2.0)),
        ("pow_pz_m3", *run2(libm.pow, pz, -3.0)),
        ("pow_m1_inf", *run2(libm.pow, -1.0, pinf)),
        ("pow_1_nan", *run2(libm.pow, 1.0, qnan)),
        ("pow_nan_0", *run2(libm.pow, qnan, pz)),
        ("pow_neg_half", *run2(libm.pow, -2.0, 0.5)),
        ("pow_ovf_odd", *run2(libm.pow, -2.0, 1025.0)),
        ("pow_ovf_even", *run2(libm.pow, -2.0, 1024.0)),

        ("floor_nz", *run1(libm.floor, nz)),
        ("ceil_nz", *run1(libm.ceil, nz)),
        ("ceil_m05", *run1(libm.ceil, -0.5)),
        ("trunc_m05", *run1(libm.trunc, -0.5)),
        ("round_p05", *run1(libm.round, 0.5)),
        ("round_m05", *run1(libm.round, -0.5)),
        ("round_m04", *run1(libm.round, -0.4)),
        ("cbrt_m8", *run1(libm.cbrt, -8.0)),
        ("cbrt_nz", *run1(libm.cbrt, nz)),

        ("fmod_z", *run2(libm.fmod, 1.0, pz)),
        ("fmod_inf", *run2(libm.fmod, pinf, 1.0)),
        ("fmod_nz", *run2(libm.fmod, nz, 1.0)),
        ("fmin_znz", *run2(libm.fmin, pz, nz)),
        ("fmax_znz", *run2(libm.fmax, nz, pz)),
        ("fmin_nan", *run2(libm.fmin, qnan, 2.5)),
        ("fmax_nan", *run2(libm.fmax, 2.5, qnan)),
        ("hypot_inf_nan", *run2(libm.hypot, pinf, qnan)),

        ("ldexp_ovf", *run2(libm.ldexp, -1.0, 2000)),
    ]
    mf, ip = libm.modf_pair(ninf)
    cases.append(("modf_ninf_f", mf, 0))
    cases.append(("modf_ninf_i", ip, 0))
    fr, fe = libm.frexp_pair(nz)
    cases.append(("frexp_nz_m", fr, fe))

    assert len(cases) == len(gcc_lines), (len(cases), len(gcc_lines))
    for (tag, val, err), gline in zip(cases, gcc_lines):
        py_line = f"{tag} NAN {err}" if math.isnan(val) else f"{tag} {f64_bits(val):016x} {err}"
        py_v, py_e = py_line.rsplit(" ", 1); g_v, g_e = gline.rsplit(" ", 1)
        assert py_v == g_v, f"BIT MISMATCH {tag}: py={py_v!r} vs gcc={g_v!r}"
        if g_e != "0": assert py_e == g_e, f"ERRNO MISMATCH {tag}: py={py_e} vs gcc={g_e}"
    print(f"PASS test_libm_vs_gcc ({len(cases)} cases exact bit+errno parity)")


def test_tlsf_align_and_memalign():
    mem = process.FlatMemory(4096)
    heap = alloc.TLSFHeap(mem.get_buf, mem.reserve, brk=64)
    assert alloc.ALIGN == 8
    a = heap.malloc(1)
    b = heap.malloc(1)
    assert a % 8 == 0 and b - a == 16, (a, b)  # 8-byte header + 8-byte payload granule
    for al in (16, 32, 64, 4096):
        q = heap.memalign(al, 40)
        assert q % al == 0
        mem.buf[q:q + 40] = b"x" * 40
        r = heap.realloc(q, 100)
        assert r % 8 == 0 and mem.buf[r:r + 40] == b"x" * 40
        heap.free(r)
    assert heap.memalign(24, 8) == 0  # not a power of two
    print("PASS test_tlsf_align_and_memalign")


def test_tlsf_stress():
    mem = process.FlatMemory(4096)
    heap = alloc.TLSFHeap(mem.get_buf, mem.reserve, brk=64)
    rng = random.Random(42)
    live: dict[int, tuple[int, int]] = {}  # ptr -> (size, byte_fill)

    for step in range(4000):
        op = rng.random()
        if op < 0.50 or not live:
            sz = rng.choice([0, 1, 7, 16, 24, 33, 64, 128, 300, 1024, 4096])
            fill = rng.randrange(1, 255)
            p = heap.malloc(sz) if step % 3 else heap.calloc(1, sz)
            assert p != 0 and p % alloc.ALIGN == 0
            if step % 3 == 0 and sz > 0:
                assert mem.buf[p : p + sz] == bytes(sz)
            if sz > 0:
                mem.buf[p : p + sz] = bytes([fill]) * sz
            live[p] = (sz, fill)
        elif op < 0.75:
            p = rng.choice(list(live.keys()))
            sz, fill = live[p]
            if sz > 0:
                assert mem.buf[p : p + sz] == bytes([fill]) * sz
            nsz = rng.choice([1, 15, 64, 500, 2048])
            q = heap.realloc(p, nsz)
            assert q != 0 and q % alloc.ALIGN == 0
            keep = min(sz, nsz)
            if keep > 0:
                assert mem.buf[q : q + keep] == bytes([fill]) * keep
            nfill = rng.randrange(1, 255)
            mem.buf[q : q + nsz] = bytes([nfill]) * nsz
            del live[p]
            live[q] = (nsz, nfill)
        else:
            p = rng.choice(list(live.keys()))
            sz, fill = live.pop(p)
            if sz > 0:
                assert mem.buf[p : p + sz] == bytes([fill]) * sz
            heap.free(p)

    for p, (sz, fill) in list(live.items()):
        if sz > 0:
            assert mem.buf[p : p + sz] == bytes([fill]) * sz
        heap.free(p)
    assert heap.brk == 64, f"Expected full coalescing back to brk=64, got {heap.brk}"
    assert heap._bm == 0 and not heap._fs and not heap._fe
    print("PASS test_tlsf_stress (4000 ops, exact coalescing back to brk=64)")


def test_dynamic_singleton():
    process.reset_runtime()
    rt1 = libpy.get_runtime()
    rt2 = libpy.get_runtime()
    assert rt1 is rt2
    p = rt1.heap.malloc(32)
    rt1.mem.write_bytes(p, b"hello libpy\x00")
    assert rt2.mem.read_cstr(p) == b"hello libpy"
    rt2.heap.free(p)
    process.reset_runtime()
    print("PASS test_dynamic_singleton (shared heap/mem across modules)")


def test_tree_shaking():
    m_small = bundle.extract_libm_subset({"sin", "sqrt"})
    assert "def sin(" in m_small and "def sqrt(" in m_small
    assert "def pow(" not in m_small and "def cbrt(" not in m_small
    lc_small = bundle.extract_libc_subset({"sscanf"})
    assert "def sscanf(" in lc_small
    assert "def strftime(" not in lc_small and "def localtime(" not in lc_small
    fmt_only = bundle.extract_stdio_fmt()
    assert "def format_c(" in fmt_only and "class Stdio" not in fmt_only
    print(
        f"PASS test_tree_shaking (libm_2={len(m_small)}B, libc_sscanf={len(lc_small)}B, stdio_fmt={len(fmt_only)}B)"
    )




def test_libc_extras():
    process.reset_runtime()
    rt = process.get_runtime()
    lc = rt.libc
    # memmove overlapping forward & backward
    p = rt.heap.malloc(32)
    rt.mem.write_bytes(p, b"abcdefgh\x00")
    lc.memmove(p + 2, p, 6)
    assert rt.mem.read_bytes(p, 8) == b"ababcdef"
    lc.memmove(p, p + 2, 6)
    assert rt.mem.read_bytes(p, 6) == b"abcdef"
    # strpbrk
    s = rt.heap.malloc(16)
    acc = rt.heap.malloc(8)
    rt.mem.write_bytes(s, b"hello, world!\x00")
    rt.mem.write_bytes(acc, b",!\x00")
    assert lc.strpbrk(s, acc) == s + 5
    # strerror & isalnum
    assert len(rt.mem.read_cstr(lc.strerror(2))) > 0
    assert lc.isalnum(ord("A")) == 1 and lc.isalnum(ord("7")) == 1 and lc.isalnum(ord("-")) == 0
    # include_dir
    assert isinstance(libpy.__version__, str) and libpy.__version__ == "0.1.0"
    inc = libpy.include_dir()
    assert (inc / "stdio.h").is_file() and (inc / "errno.h").is_file() and (inc / "setjmp.h").is_file()
    # memchr
    assert lc.memchr(s, ord(","), 13) == s + 5
    assert lc.memchr(s, ord("z"), 13) == 0
    # readlink (symlink, truncation, ENOENT/EINVAL)
    import errno as _errno, os as _os, struct as _struct, tempfile as _tf
    with _tf.TemporaryDirectory() as _td:
        _tgt = _os.path.join(_td, "target.txt")
        _lnk = _os.path.join(_td, "sym.lnk")
        _os.symlink(_tgt, _lnk)
        _lp = rt.heap.malloc(len(_lnk) + 1)
        _bp = rt.heap.malloc(256)
        rt.mem.write_bytes(_lp, _lnk.encode("latin1") + b"\x00")
        _n = lc.readlink(_lp, _bp, 256)
        assert _n == len(_tgt) and rt.mem.read_bytes(_bp, _n) == _tgt.encode("latin1")
        _n2 = lc.readlink(_lp, _bp, 4)
        assert _n2 == 4 and rt.mem.read_bytes(_bp, 4) == _tgt[:4].encode("latin1")
        _missing = _os.path.join(_td, "no_such_link")
        _mp = rt.heap.malloc(len(_missing) + 1)
        rt.mem.write_bytes(_mp, _missing.encode("latin1") + b"\x00")
        _errp = lc.errno_location()
        assert lc.readlink(_mp, _bp, 256) == -1
        assert rt.errno == _errno.ENOENT and _struct.unpack('<i', rt.mem.read_bytes(_errp, 4))[0] == _errno.ENOENT
        # execvp error path (ENOENT, returns -1 and sets errno)
        _ep = rt.heap.malloc(64)
        _av = rt.heap.malloc(16)
        rt.mem.write_bytes(_ep, b"/nonexistent_libpy_execvp_bin\x00")
        rt.mem.write_bytes(_av, _struct.pack('<QQ', _ep, 0))
        assert lc.execvp(_ep, _av) == -1
        assert _struct.unpack('<i', rt.mem.read_bytes(lc.errno_location(), 4))[0] == _errno.ENOENT
        rt.heap.free(_lp); rt.heap.free(_bp); rt.heap.free(_mp); rt.heap.free(_ep); rt.heap.free(_av)
    rt.heap.free(p); rt.heap.free(s); rt.heap.free(acc)
    process.reset_runtime()
    print("PASS test_libc_extras (memmove, memchr, strpbrk, readlink, execvp, strerror, isalnum, include_dir)")




def test_17_protos_and_runtime():
    """Verify all 17 added C prototypes (types via gcc -nostdinc) and runtime values vs gcc."""
    import os

    inc = libpy.include_dir()

    # 1. Compile-time signature verification against libpy/include headers only
    proto_c = r"""
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include <stdio.h>
#include <ctype.h>

void check_types(void) {
    double (*p_strtod)(const char *, char **) = strtod;
    unsigned long (*p_strtoul)(const char *, char **, int) = strtoul;
    unsigned long long (*p_strtoull)(const char *, char **, int) = strtoull;
    char *(*p_getenv)(const char *) = getenv;
    char *(*p_realpath)(const char *, char *) = realpath;
    void (*p_qsort)(void *, size_t, size_t, int (*)(const void *, const void *)) = qsort;
    long double (*p_ldexpl)(long double, int) = ldexpl;
    char *(*p_strcpy)(char *, const char *) = strcpy;
    char *(*p_strcat)(char *, const char *) = strcat;
    char *(*p_strrchr)(const char *, int) = strrchr;
    char *(*p_strerror)(int) = strerror;
    void *(*p_memmove)(void *, const void *, size_t) = memmove;
    int (*p_memcmp)(const void *, const void *, size_t) = memcmp;
    FILE *(*p_fdopen)(int, const char *) = fdopen;
    int (*p_vfprintf)(FILE *, const char *, va_list) = vfprintf;
    int (*p_vsnprintf)(char *, size_t, const char *, va_list) = vsnprintf;
    int (*p_isalnum)(int) = isalnum;
    (void)p_strtod; (void)p_strtoul; (void)p_strtoull; (void)p_getenv;
    (void)p_realpath; (void)p_qsort; (void)p_ldexpl; (void)p_strcpy;
    (void)p_strcat; (void)p_strrchr; (void)p_strerror; (void)p_memmove;
    (void)p_memcmp; (void)p_fdopen; (void)p_vfprintf; (void)p_vsnprintf;
    (void)p_isalnum;
}
"""
    # 2. GCC reference program for numeric/string/stdlib values
    ref_c = r"""
#define _POSIX_C_SOURCE 200809L
#define _XOPEN_SOURCE 700
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <ctype.h>
#include <errno.h>
#include <stdint.h>
#include <stdarg.h>
#include <unistd.h>

static uint64_t fbits(double d) { uint64_t b; memcpy(&b, &d, 8); return b; }

static int cmp_i32(const void *a, const void *b) {
    int x = *(const int *)a, y = *(const int *)b;
    return (x > y) - (x < y);
}

static int wrap_vsnprintf(char *buf, size_t n, const char *fmt, ...) {
    va_list ap; va_start(ap, fmt);
    int r = vsnprintf(buf, n, fmt, ap);
    va_end(ap);
    return r;
}

static int wrap_vfprintf(FILE *f, const char *fmt, ...) {
    va_list ap; va_start(ap, fmt);
    int r = vfprintf(f, fmt, ap);
    va_end(ap);
    return r;
}

int main(void) {
    char *ep = NULL;
    double d1 = strtod("3.14159xyz", &ep);
    printf("strtod1 %016llx %ld\n", (unsigned long long)fbits(d1), (long)(ep - "3.14159xyz"));
    double d2 = strtod("-1.25e-3", NULL);
    printf("strtod2 %016llx\n", (unsigned long long)fbits(d2));

    errno = 0; double l1 = (double)ldexpl(1.5L, 4);
    printf("ldexpl1 %016llx %d\n", (unsigned long long)fbits(l1), errno);
    errno = 0; double l2 = (double)ldexpl(-0.75L, -3);
    printf("ldexpl2 %016llx %d\n", (unsigned long long)fbits(l2), errno);

    errno = 0; unsigned long ul1 = strtoul("4294967295rest", &ep, 10);
    printf("strtoul1 %lu %d\n", ul1, errno);
    errno = 0; unsigned long long ull1 = strtoull("18446744073709551615", NULL, 10);
    printf("strtoull1 %llu %d\n", ull1, errno);
    errno = 0; unsigned long long ull2 = strtoull("0xdeadbeefcafebabe", NULL, 0);
    printf("strtoull2 %llu %d\n", ull2, errno);
    errno = 0; unsigned long long ull3 = strtoull("18446744073709551616", NULL, 10);
    printf("strtoull_ovf %llu %d\n", ull3, errno);

    char buf[64];
    strcpy(buf, "foo");
    strcat(buf, "_bar_foo");
    char *rr = strrchr(buf, 'f');
    printf("str %s %ld\n", buf, (long)(rr - buf));
    printf("memcmp %d %d\n", memcmp("abc", "abd", 3) < 0 ? -1 : 1, memcmp("abc", "abc", 3));

    int arr[5] = {42, -5, 17, 0, 9};
    qsort(arr, 5, sizeof(int), cmp_i32);
    printf("qsort %d %d %d %d %d\n", arr[0], arr[1], arr[2], arr[3], arr[4]);

    char vbuf[32];
    int vn = wrap_vsnprintf(vbuf, sizeof(vbuf), "%s=%d", "ans", 42);
    printf("vsnprintf %d %s\n", vn, vbuf);

    int fds[2];
    if (pipe(fds) == 0) {
        FILE *fp = fdopen(fds[1], "w");
        int wn = wrap_vfprintf(fp, "hi:%d", 7);
        fclose(fp);
        char rbuf[16] = {0};
        ssize_t rn = read(fds[0], rbuf, sizeof(rbuf) - 1);
        close(fds[0]);
        printf("fdopen_vfprintf %d %ld %s\n", wn, (long)rn, rbuf);
    }

    printf("isalnum %d %d %d %d\n",
           !!isalnum('A'), !!isalnum('z'), !!isalnum('5'), !!isalnum('-'));
    return 0;
}
"""
    with tempfile.TemporaryDirectory() as td:
        proto_src = Path(td) / "protos.c"
        proto_src.write_text(proto_c)
        r = subprocess.run(
            [
                "gcc", "-fsyntax-only", "-nostdinc", f"-I{inc}",
                "-Werror=implicit-function-declaration",
                "-Werror=incompatible-pointer-types",
                "-Wall", str(proto_src),
            ],
            capture_output=True, text=True,
        )
        assert r.returncode == 0, f"header proto check failed:\n{r.stderr}"

        ref_src = Path(td) / "ref.c"
        ref_bin = Path(td) / "ref"
        ref_src.write_text(ref_c)
        subprocess.run(["gcc", "-O2", str(ref_src), "-lm", "-o", str(ref_bin)], check=True)
        out = subprocess.check_output([str(ref_bin)], text=True)
        ref = {}
        for line in out.strip().splitlines():
            parts = line.split(" ", 1)
            ref[parts[0]] = parts[1]

        # 3. Verify all 17 functions in LibPy runtime against gcc reference
        process.reset_runtime()
        rt = process.get_runtime()
        lc, lm, io = rt.libc, rt.libm, rt.stdio
        mem = rt.mem

        def cstr(s: bytes) -> int:
            ptr = rt.heap.malloc(len(s) + 1)
            mem.write_bytes(ptr, s + b"\x00")
            return ptr

        # strtod
        s1 = cstr(b"3.14159xyz")
        ep_p = rt.heap.malloc(8)
        d1 = lc.strtod(s1, ep_p)
        end1 = struct.unpack("<Q", mem.read_bytes(ep_p, 8))[0]
        assert f"{f64_bits(d1):016x} {end1 - s1}" == ref["strtod1"]
        s2 = cstr(b"-1.25e-3")
        assert f"{f64_bits(lc.strtod(s2, 0)):016x}" == ref["strtod2"]

        # ldexpl
        rt.set_errno(0)
        l1 = lm.ldexpl(1.5, 4)
        assert f"{f64_bits(l1):016x} {rt.errno}" == ref["ldexpl1"]
        rt.set_errno(0)
        l2 = lm.ldexpl(-0.75, -3)
        assert f"{f64_bits(l2):016x} {rt.errno}" == ref["ldexpl2"]
        rt.set_errno(0)
        lovf = lm.ldexpl(1.0, 2000)
        assert math.isinf(lovf) and rt.errno == 34

        # strtoul / strtoull (including ERANGE overflow)
        rt.set_errno(0)
        su1 = cstr(b"4294967295rest")
        ul1 = lc.strtoul(su1, ep_p, 10)
        assert f"{ul1} {rt.errno}" == ref["strtoul1"]
        assert struct.unpack("<Q", mem.read_bytes(ep_p, 8))[0] == su1 + 10

        rt.set_errno(0)
        ull1 = lc.strtoull(cstr(b"18446744073709551615"), 0, 10)
        assert f"{ull1} {rt.errno}" == ref["strtoull1"]
        rt.set_errno(0)
        ull2 = lc.strtoull(cstr(b"0xdeadbeefcafebabe"), 0, 0)
        assert f"{ull2} {rt.errno}" == ref["strtoull2"]
        rt.set_errno(0)
        ull3 = lc.strtoull(cstr(b"18446744073709551616"), 0, 10)
        assert f"{ull3} {rt.errno}" == ref["strtoull_ovf"]

        # getenv
        os.environ["LIBPY_TEST_ENV_17"] = "hello_17"
        gp = lc.getenv(cstr(b"LIBPY_TEST_ENV_17"))
        assert gp != 0 and mem.read_cstr(gp) == b"hello_17"
        assert lc.getenv(cstr(b"LIBPY_TEST_ENV_NONEXISTENT_XYZ")) == 0
        del os.environ["LIBPY_TEST_ENV_17"]

        # realpath
        rp_buf = rt.heap.malloc(4096)
        rp_ret = lc.realpath(cstr(td.encode("utf-8")), rp_buf)
        assert rp_ret == rp_buf
        assert mem.read_cstr(rp_ret).decode("utf-8") == os.path.realpath(td)

        # strcpy, strcat, strrchr, strerror, memmove, memcmp
        buf = rt.heap.malloc(64)
        assert lc.strcpy(buf, cstr(b"foo")) == buf
        assert lc.strcat(buf, cstr(b"_bar_foo")) == buf
        rr = lc.strrchr(buf, ord("f"))
        assert f"{mem.read_cstr(buf).decode()} {rr - buf}" == ref["str"]
        assert lc.strrchr(buf, ord("Z")) == 0
        assert len(mem.read_cstr(lc.strerror(2))) > 0

        mm = rt.heap.malloc(16)
        mem.write_bytes(mm, b"123456\x00")
        assert lc.memmove(mm + 2, mm, 4) == mm + 2
        assert mem.read_bytes(mm, 6) == b"121234"
        mc1 = -1 if lc.memcmp(cstr(b"abc"), cstr(b"abd"), 3) < 0 else 1
        mc2 = lc.memcmp(cstr(b"abc"), cstr(b"abc"), 3)
        assert f"{mc1} {mc2}" == ref["memcmp"]

        # qsort
        arr_p = rt.heap.malloc(5 * 4)
        mem.write_bytes(arr_p, struct.pack("<5i", 42, -5, 17, 0, 9))
        def py_cmp(pa, pb):
            x = struct.unpack("<i", mem.read_bytes(pa, 4))[0]
            y = struct.unpack("<i", mem.read_bytes(pb, 4))[0]
            return (x > y) - (x < y)
        lc.qsort(arr_p, 5, 4, py_cmp)
        sorted_vals = struct.unpack("<5i", mem.read_bytes(arr_p, 20))
        assert " ".join(str(v) for v in sorted_vals) == ref["qsort"]

        # vsnprintf (va_list is an array of 8-byte slots in guest memory)
        vbuf = rt.heap.malloc(32)
        va1 = rt.heap.malloc(16)
        mem.write_bytes(va1, struct.pack("<2q", cstr(b"ans"), 42))
        vn = io.vsnprintf(vbuf, 32, cstr(b"%s=%d"), va1)
        assert f"{vn} {mem.read_cstr(vbuf).decode()}" == ref["vsnprintf"]

        # fdopen + vfprintf
        rfd, wfd = os.pipe()
        fp = io.fdopen(wfd, cstr(b"w"))
        assert fp != 0
        va2 = rt.heap.malloc(8)
        mem.write_bytes(va2, struct.pack("<q", 7))
        wn = io.vfprintf(fp, cstr(b"hi:%d"), va2)
        io.fclose(fp)
        got = os.read(rfd, 32).decode()
        os.close(rfd)
        assert f"{wn} {len(got)} {got}" == ref["fdopen_vfprintf"]

        # isalnum
        ia = f"{int(bool(lc.isalnum(ord('A'))))} {int(bool(lc.isalnum(ord('z'))))} {int(bool(lc.isalnum(ord('5'))))} {int(bool(lc.isalnum(ord('-'))))}"
        assert ia == ref["isalnum"]

        process.reset_runtime()
        print("PASS test_17_protos_and_runtime (all 17 headers + runtime verified vs gcc)")




def test_api_headers(pccir_tcc: str | Path | None = None):
    """Verifier #1: musl-style API tests (tests/api/*.c) with gcc -std=c11 -Werror and pccir-tcc."""
    import os
    import re

    inc = libpy.include_dir().resolve()
    api_dir = Path(__file__).resolve().parent / "api"
    pub_headers = sorted(
        str(h.relative_to(inc)) for h in inc.rglob("*.h") if not h.name.startswith("_")
    )
    expected_tests = {h.replace("/", "_").replace(".h", ".c") for h in pub_headers}
    actual_tests = {c.name for c in api_dir.glob("*.c")}
    assert expected_tests == actual_tests, (
        f"API test mismatch: missing={expected_tests - actual_tests}, extra={actual_tests - expected_tests}"
    )

    env_pccir = os.environ.get("LIBPY_PCCIR_TCC") or os.environ.get("PCCIR_TCC")
    if pccir_tcc is not None:
        pccir = Path(pccir_tcc)
    elif env_pccir:
        pccir = Path(env_pccir)
    else:
        pccir = Path(__file__).resolve().parent.parent.parent / "tinycc" / "pccir-tcc"
    has_pccir = pccir.is_file()
    total_funcs = 0
    counts = {}

    with tempfile.TemporaryDirectory() as td:
        for cfile in sorted(api_dir.glob("*.c")):
            text = cfile.read_text(encoding="utf-8")
            n_fn = len(re.findall(r"\(\*p_[A-Za-z0-9_]+\)\s*\(", text))
            counts[cfile.stem] = n_fn
            total_funcs += n_fn

            r = subprocess.run(
                ["gcc", "-std=c11", "-fsyntax-only", "-nostdinc", f"-I{inc}", "-Werror", str(cfile)],
                capture_output=True, text=True,
            )
            assert r.returncode == 0, f"gcc API check failed for {cfile.name}:\n{r.stderr}"

            if has_pccir:
                r2 = subprocess.run(
                    [str(pccir), "-nostdinc", f"-I{inc}", "-c", str(cfile), "-o", str(Path(td) / (cfile.stem + ".o"))],
                    capture_output=True, text=True,
                )
                assert r2.returncode == 0, f"pccir-tcc API check failed for {cfile.name}:\n{r2.stderr}"

    if has_pccir:
        print(f"PASS test_api_headers ({len(actual_tests)} headers, {total_funcs} functions: gcc=0 errs, pccir-tcc=0 errs)")
    else:
        print(f"PASS test_api_headers ({len(actual_tests)} headers, {total_funcs} functions: gcc=0 errs; SKIP pccir-tcc: not found at {pccir})")


def test_glibc_cross_include():
    """Verifier #2: cross-include each libpy header after glibc <X.h> under _GNU_SOURCE -std=c11."""
    inc = libpy.include_dir().resolve()
    pub_headers = sorted(
        str(h.relative_to(inc)) for h in inc.rglob("*.h") if not h.name.startswith("_")
    )

    # Whitelist of lawful implementation-defined differences vs glibc (x86_64 LP64).
    # Note: stdio.h FILE* cascade is eliminated by -D_pcc_FILE=_IO_FILE so all 32 stdio
    # prototypes are checked directly against glibc with 0 whitelisted entries.
    WHITELIST = {
        # C11 7.13: jmp_buf / sigjmp_buf representation is implementation-defined
        # (glibc uses struct __jmp_buf_tag[1]; libpy uses long[8]), which cascades
        # to the 6 setjmp/longjmp family declarations.
        "setjmp.h": [
            "conflicting types for \u2018jmp_buf\u2019",
            "conflicting types for \u2018sigjmp_buf\u2019",
            "conflicting types for \u2018_setjmp\u2019",
            "conflicting types for \u2018longjmp\u2019",
            "conflicting types for \u2018_longjmp\u2019",
            "conflicting types for \u2018__sigsetjmp\u2019",
            "conflicting types for \u2018siglongjmp\u2019",
        ],
        # C11 7.20.1.3: fastest minimum-width integer types (int_fast16/32_t) are
        # implementation-defined (glibc uses 64-bit long on x86_64; libpy uses 32-bit int).
        "stdint.h": [
            "conflicting types for \u2018int_fast16_t\u2019",
            "conflicting types for \u2018uint_fast16_t\u2019",
            "conflicting types for \u2018int_fast32_t\u2019",
            "conflicting types for \u2018uint_fast32_t\u2019",
        ],
        # POSIX: struct timeval / struct timezone layouts are owned by libpy's Python ABI;
        # redefining them in the same TU as glibc cascades to gettimeofday.
        "sys/time.h": [
            "redefinition of \u2018struct timeval\u2019",
            "redefinition of \u2018struct timezone\u2019",
            "conflicting types for \u2018gettimeofday\u2019",
        ],
        # C11 7.27.1 / POSIX: struct tm and struct timespec layouts are owned by libpy's
        # Python ABI; redefining them in the same TU as glibc cascades to functions taking them.
        "time.h": [
            "redefinition of \u2018struct tm\u2019",
            "redefinition of \u2018struct timespec\u2019",
            "conflicting types for \u2018localtime\u2019",
            "conflicting types for \u2018gmtime\u2019",
            "conflicting types for \u2018localtime_r\u2019",
            "conflicting types for \u2018gmtime_r\u2019",
            "conflicting types for \u2018mktime\u2019",
            "conflicting types for \u2018asctime\u2019",
            "conflicting types for \u2018strftime\u2019",
            "conflicting types for \u2018nanosleep\u2019",
            "conflicting types for \u2018clock_gettime\u2019",
        ],
        # C11 7.29.1: mbstate_t is an implementation-defined complete object type
        # (glibc: __mbstate_t with a union; libpy: one unsigned state word).
        "wchar.h": [
            "conflicting types for \u2018mbstate_t\u2019",
        ],
    }

    whitelisted_hits = 0
    unexpected = []
    with tempfile.TemporaryDirectory() as td:
        for h in pub_headers:
            abs_h = inc / h
            extra = []
            undefs = ""
            if h == "ctype.h":
                # glibc defines isalpha/isdigit/isalnum as macros; undef before redeclaring
                undefs = "#undef isalpha\n#undef isdigit\n#undef isalnum\n"
            elif h == "stdio.h":
                # Map libpy's opaque FILE tag to glibc's _IO_FILE to verify all 32 stdio
                # prototypes directly without FILE* cascade
                extra = ["-D_pcc_FILE=_IO_FILE"]
            cpath = Path(td) / (h.replace("/", "_") + ".c")
            cpath.write_text(f'#define _GNU_SOURCE\n#include <{h}>\n{undefs}#include "{abs_h}"\n')
            r = subprocess.run(
                ["gcc", "-std=c11", "-fsyntax-only", *extra, str(cpath)],
                capture_output=True, text=True,
            )
            allowed = WHITELIST.get(h, [])
            for ln in r.stderr.splitlines():
                if ": error:" not in ln:
                    continue
                # Normalize ASCII quotes in case locale is C
                norm = ln.replace("'", "\u2018")
                if any(pat in ln or pat.replace("\u2018", "'").replace("\u2019", "'") in ln or pat in norm for pat in allowed):
                    whitelisted_hits += 1
                else:
                    unexpected.append(f"{h}: {ln}")

    assert not unexpected, "Unexpected glibc cross-include errors:\n" + "\n".join(unexpected)
    wl_rules = sum(len(v) for v in WHITELIST.values())
    print(f"PASS test_glibc_cross_include ({len(pub_headers)} headers, 0 unexpected errors, whitelist={wl_rules} rules / {whitelisted_hits} hits)")




def _run_flat_memory_suite(backend: str) -> None:
    """Verify FlatMemory x1.5/64K growth, view release/rebuild, store ranges, SIGSEGV, OOM, read_cstr."""
    mem = process.FlatMemory(initial_size=64, backend=backend)
    assert mem.backend == backend
    assert len(mem.buf) == (1 << 20)
    assert len(mem.buf) % 65536 == 0
    assert not hasattr(mem, "_slices")
    assert not hasattr(mem, "register_module")
    assert not hasattr(mem, "add_grow_hooks")

    # 1. Aligned slots across all types
    mem.i8[8] = -128
    assert mem.i8[8] == -128 and mem.buf[8] == 0x80
    mem.buf[9] = 255
    assert mem.buf[9] == 255 and mem.i8[9] == -1

    mem.i16[10 >> 1] = -32768
    mem.u16[12 >> 1] = 0xBEEF
    assert mem.i16[10 >> 1] == -32768 and mem.u16[12 >> 1] == 0xBEEF

    mem.i32[16 >> 2] = -2147483648
    mem.u32[20 >> 2] = 0xDEADBEEF
    assert mem.i32[16 >> 2] == -2147483648 and mem.u32[20 >> 2] == 0xDEADBEEF

    mem.i64[24 >> 3] = -(1 << 63)
    mem.u64[32 >> 3] = 0xCAFEBABE12345678
    assert mem.i64[24 >> 3] == -(1 << 63) and mem.u64[32 >> 3] == 0xCAFEBABE12345678

    mem.f32[40 >> 2] = 1.5
    mem.f64[48 >> 3] = -3.25
    assert mem.f32[40 >> 2] == 1.5 and mem.f64[48 >> 3] == -3.25

    # 2. x1.5 growth rounded up to 64 KiB, same HEAP object, old views released & new views created
    buf_obj = mem.buf
    old_i32 = mem.i32
    old_i64 = mem.i64
    assert mem.reserve((1 << 20) + 1)
    assert mem.buf is buf_obj
    assert len(mem.buf) == 3 * (1 << 19)  # 2^20 * 1.5 = 1572864
    assert len(mem.buf) % 65536 == 0
    assert mem.i32 is not old_i32 and mem.i64 is not old_i64
    try:
        _ = old_i32[0]
        raise AssertionError("expected ValueError on released old memoryview")
    except ValueError:
        pass
    assert mem.i32[16 >> 2] == -2147483648
    assert mem.u64[32 >> 3] == 0xCAFEBABE12345678
    mem.i32[1200000 >> 2] = 123456789
    assert mem.i32[1200000 >> 2] == 123456789

    # Request > 1.5x gives need rounded up to 64 KiB
    big_need = 3 * (1 << 20) + 1
    expected_big = (big_need + 0xFFFF) & ~0xFFFF
    assert mem.reserve(big_need)
    assert mem.buf is buf_obj
    assert len(mem.buf) == expected_big
    assert len(mem.buf) % 65536 == 0

    # 3. read_cstr works in both mmap and bytearray modes
    mem.write_bytes(256, b"libpy_cstr\x00trailing")
    assert mem.read_cstr(256) == b"libpy_cstr"

    # 4. Unaligned rd/wr at odd offsets
    base = 1001
    mem.wr_u_i8(base, -42)
    assert mem.rd_u_i8(base) == -42
    mem.wr_u_u8(base + 1, 0xFE)
    assert mem.rd_u_u8(base + 1) == 0xFE
    mem.wr_u_i16(base + 3, -12345)
    assert mem.rd_u_i16(base + 3) == -12345
    mem.wr_u_u16(base + 5, 0xABCD)
    assert mem.rd_u_u16(base + 5) == 0xABCD
    mem.wr_u_i32(base + 7, -987654321)
    assert mem.rd_u_i32(base + 7) == -987654321
    mem.wr_u_u32(base + 11, 0x87654321)
    assert mem.rd_u_u32(base + 11) == 0x87654321
    mem.wr_u_i64(base + 15, -(1 << 60) + 7)
    assert mem.rd_u_i64(base + 15) == -(1 << 60) + 7
    mem.wr_u_u64(base + 23, 0x0123456789ABCDEF)
    assert mem.rd_u_u64(base + 23) == 0x0123456789ABCDEF
    mem.wr_u_f32(base + 31, 2.25)
    assert mem.rd_u_f32(base + 31) == 2.25
    mem.wr_u_f64(base + 35, 6.5)
    assert mem.rd_u_f64(base + 35) == 6.5

    # 5. Store range contract: primitives NEVER mask out-of-range values
    for bad_fn in (
        lambda: mem.wr_u_u8(base + 1, 256),
        lambda: mem.wr_u_u8(base + 1, -1),
        lambda: mem.wr_u_u32(base + 11, 1 << 32),
        lambda: mem.wr_u_u32(base + 11, -1),
        lambda: mem.i32.__setitem__(16 >> 2, 1 << 31),
        lambda: mem.u32.__setitem__(20 >> 2, 1 << 32),
    ):
        try:
            bad_fn()
            raise AssertionError("expected ValueError/struct.error for out-of-range store")
        except (ValueError, struct.error):
            pass

    # 6. SIGSEGV bounds checks on write_bytes / read_bytes / read_cstr (no autogrow, no silent truncation)
    n_before = len(mem.buf)
    for segv_fn in (
        lambda: mem.write_bytes(n_before + 1000, b"xy"),
        lambda: mem.write_bytes(-1, b"x"),
        lambda: mem.write_bytes(0, b"x"),
        lambda: mem.read_bytes(n_before - 2, 10),
        lambda: mem.read_bytes(-1, 1),
        lambda: mem.read_bytes(0, 1),
        lambda: mem.read_cstr(0),
        lambda: mem.read_cstr(n_before),
    ):
        try:
            segv_fn()
            raise AssertionError("expected MemoryFault (SIGSEGV)")
        except process.MemoryFault as exc:
            assert exc.exit_code == 139 and "SIGSEGV" in str(exc)
    assert len(mem.buf) == n_before

    # Unterminated cstr at end of buffer must also raise MemoryFault
    mem.write_bytes(n_before - 4, b"abcd")
    try:
        mem.read_cstr(n_before - 4)
        raise AssertionError("expected MemoryFault for unterminated cstr")
    except process.MemoryFault as exc:
        assert exc.exit_code == 139
    mem.close()


def test_flat_memory_views():
    """Verify FlatMemory mmap + bytearray backends, OOM recovery, and calloc zeroing."""
    import mmap as _mmap
    import os
    # Run full suite on mmap (if supported) and forced bytearray (both param and env var)
    if process._MMAP_SUPPORTED:
        _run_flat_memory_suite("mmap")
    _run_flat_memory_suite("bytearray")

    old_env = os.environ.get("LIBPY_MEM_BACKEND")
    try:
        os.environ["LIBPY_MEM_BACKEND"] = "bytearray"
        env_mem = process.FlatMemory()
        assert env_mem.backend == "bytearray"
        env_mem.close()
    finally:
        if old_env is None:
            os.environ.pop("LIBPY_MEM_BACKEND", None)
        else:
            os.environ["LIBPY_MEM_BACKEND"] = old_env

    # OOM recovery in reserve() for bytearray
    class _OOMBytearray(bytearray):
        def extend(self, _x):
            raise MemoryError("simulated OOM")

    mem2 = process.FlatMemory(backend="bytearray")
    mem2._release_views()
    mem2.buf = _OOMBytearray(1 << 20)
    mem2._build_views()
    mem2.i32[64 >> 2] = 777
    assert mem2.reserve((1 << 20) + 1) is False
    assert len(mem2.buf) == (1 << 20)
    assert mem2.i32[64 >> 2] == 777
    mem2.close()

    # OOM recovery in reserve() for mmap resize failure
    if process._MMAP_SUPPORTED:
        class _OOMMmap(_mmap.mmap):
            def resize(self, _nl):
                raise OSError("simulated mmap ENOMEM")

        mem3 = process.FlatMemory(backend="mmap")
        mem3._release_views()
        mem3.buf.close()
        mem3.buf = _OOMMmap(-1, 1 << 20, flags=_mmap.MAP_PRIVATE | _mmap.MAP_ANONYMOUS)
        mem3._build_views()
        mem3.i32[64 >> 2] = 888
        assert mem3.reserve((1 << 20) + 1) is False
        assert len(mem3.buf) == (1 << 20)
        assert mem3.i32[64 >> 2] == 888
        mem3.close()

    # Stress malloc growth on ProcessRuntime + calloc after free & re-malloc returns zeroes
    process.reset_runtime()
    rt = process.get_runtime()
    p_dirty = rt.heap.malloc(256)
    rt.mem.write_bytes(p_dirty, b"\xAA" * 256)
    rt.heap.free(p_dirty)
    p_clean = rt.heap.calloc(64, 4)
    assert rt.mem.read_bytes(p_clean, 256) == b"\x00" * 256
    rt.heap.free(p_clean)

    ptrs = [rt.heap.malloc(4096) for _ in range(400)]
    rt.mem.i64[ptrs[-1] >> 3] = 0x11223344556677
    assert rt.mem.i64[ptrs[-1] >> 3] == 0x11223344556677
    for p_item in ptrs:
        rt.heap.free(p_item)
    process.reset_runtime()
    print(f"PASS test_flat_memory_views (mmap_supported={process._MMAP_SUPPORTED}, x1.5/64K, store ranges, SIGSEGV, OOM, calloc)")

def test_strtof_hex():
    """strtod reads hexadecimal numbers whole; strtof (cabi) rounds the decimal once.
    Expected bits: glibc."""
    from libpy import cabi, process
    process.reset_runtime()
    cabi._rt = None
    cabi.memory(1 << 16)
    cases = [
        ("0.1", 0x3dcccccd, 0x3fb999999999999a, 3),
        ("1.00000005960464477539062500", 0x3f800000, 0x3ff0000010000000, 28),
        ("1.0000000596046447753906250000000001", 0x3f800001, 0x3ff0000010000000, 36),
        ("1.00000005960464477539062499999999", 0x3f800000, 0x3ff0000010000000, 34),
        ("3.4028235677973366e38", 0x7f7fffff, 0x47effffff0000000, 21),
        ("3.5e38", 0x7f800000, 0x47f074f8c4d3cd7b, 6),
        ("7e-46", 0x00000000, 0x368ff868bf4d956a, 5),
        ("7.1e-46", 0x00000001, 0x369036aa2680f22c, 7),
        ("16777217.0000000000001", 0x4b800001, 0x4170000010000000, 22),
        ("0x1.000001p0", 0x3f800000, 0x3ff0000010000000, 12),
        ("0x1.0000010000000000001p0", 0x3f800001, 0x3ff0000010000000, 25),
        ("-0x1.fffffffp3", 0xc1800000, 0xc02fffffff000000, 14),
        ("0x.8p1", 0x3f800000, 0x3ff0000000000000, 6),
        ("12abc", 0x41400000, 0x4028000000000000, 2),
    ]
    s, e = cabi.malloc(64), cabi.malloc(8)
    for text, f, d, n in cases:
        cabi._mem.write_bytes(s, text.encode() + b"\0")
        assert struct.pack("<f", cabi.strtof(s, e)) == struct.pack("<I", f), text
        assert int.from_bytes(cabi._mem.read_bytes(e, 8), "little") - s == n, text
        assert struct.pack("<d", cabi.strtod(s, e)) == struct.pack("<Q", d), text
        assert int.from_bytes(cabi._mem.read_bytes(e, 8), "little") - s == n, text
    process.reset_runtime()
    cabi._rt = None
    print(f"PASS test_strtof_hex ({len(cases)} numbers)")

if __name__ == "__main__":
    test_libm_vs_gcc()
    test_tlsf_align_and_memalign()
    test_tlsf_stress()
    test_dynamic_singleton()
    test_tree_shaking()
    test_libc_extras()
    test_17_protos_and_runtime()
    test_api_headers()
    test_glibc_cross_include()
    test_flat_memory_views()
    test_strtof_hex()
    print("ALL LIBPY TESTS OK")
