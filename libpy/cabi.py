"""C ABI of LibPy for pygen (target py313-cpython-libpy): the C library as @cfunc.

The Python function name IS the C symbol.  Generated code calls these functions directly
(`_c.printf(fmt, *args)`); `tools/pycabi.py` of the compiler reads this module statically
(AST) and writes the link stub, so a program that calls `printf` links against LibPy like
against any C library.

Calling convention (pygen):
* integers are Python ints normalized to the C type of the parameter (the caller converts);
  pointers are addresses (unsigned); `double` is a Python float;
* `...` arrives as Python positional arguments (`*_va`), already promoted;
* a `va_list` is the address of 8-byte slots (pygen's va_start layout);
* a result is a Python int / float of the C result type.

The memory, heap and stdio are the process runtime of `libpy.process`.  `start()` binds it
to the program's memory image: the heap starts at `brk`, above the program's stack.

`FN` is the process-wide function-pointer registry: a C function pointer is the address of
the function, `FN[address]` the Python function (pygen registers every function of a
program, and the C functions of this module, when the program is loaded).
"""

from __future__ import annotations

import struct as _struct
import sys
from decimal import Decimal as _Decimal
from fractions import Fraction as _Fraction

from .abi import cfunc
from .process import get_runtime

FN: dict = {}

_rt = None
_mem = None
_heap = None
_io = None
_lc = None
_atexit: list = []

_M64 = (1 << 64) - 1


def memory(top: int):
    """The process memory, at least `top` bytes; the heap starts at `top`."""
    global _rt, _mem, _heap, _io, _lc
    if _rt is None:
        _rt = get_runtime(brk=top)
        _mem, _heap, _io, _lc = _rt.mem, _rt.heap, _rt.stdio, _rt.libc
        _mem.reserve(top)
    return _mem


class _Exit(Exception):
    def __init__(self, status):
        self.status = status


def start(main, nparams: int, argv) -> int:
    """Run main(argc, argv[, envp]) with argv laid out in the heap; flush; status & 0xff."""
    if nparams:
        ptrs = []
        for a in argv:
            b = a.encode("utf-8", "surrogateescape") + b"\0"
            p = _heap.malloc(len(b))
            _mem.write_bytes(p, b)
            ptrs.append(p)
        vec = _heap.malloc(8 * (len(ptrs) + 1))
        for i, p in enumerate(ptrs + [0]):
            _mem.write_bytes(vec + 8 * i, p.to_bytes(8, "little"))
        args = (len(ptrs), vec, 0)[:nparams]
    else:
        args = ()
    try:
        status = main(*args)
        if status is None:
            status = 0
    except _Exit as e:
        status = e.status
    _run_atexit()
    _io.flush_out()
    return status & 0xFF


def _run_atexit():
    while _atexit:
        _atexit.pop()()


# ---------------------------------------------------------------- helpers

def _cstr(p):
    return _mem.read_cstr(p)


def _cmp(x, y):
    return (x > y) - (x < y)


# ---------------------------------------------------------------- stdlib

@cfunc
def malloc(n):
    return _heap.malloc(n)


@cfunc
def calloc(n, sz):
    return _heap.calloc(n, sz)


@cfunc
def realloc(p, n):
    return _heap.realloc(p, n)


@cfunc
def free(p):
    if p:
        _heap.free(p)


@cfunc
def exit(status):
    raise _Exit(status)


@cfunc
def abort():
    _io.flush_out()
    sys.stderr.flush()
    raise _Exit(134)


@cfunc
def atexit(fn):
    _atexit.append(FN[fn])
    return 0


@cfunc
def abs(x):
    return -x if x < 0 else x


labs = cfunc(abs)
llabs = abs


@cfunc
def atoi(p):
    return ((_lc.strtol(p, 0, 10) + 0x80000000) & 0xFFFFFFFF) - 0x80000000


@cfunc
def atol(p):
    return _lc.strtol(p, 0, 10)


atoll = atol


@cfunc
def strtol(p, endp, base):
    return _lc.strtol(p, endp, base)


strtoll = strtol


@cfunc
def strtoul(p, endp, base):
    return _lc.strtoul(p, endp, base) & _M64


strtoull = strtoul


@cfunc
def strtod(p, endp):
    return _lc.strtod(p, endp)


strtold = strtod                    # long double is double on this target


_F32_MAX = float.fromhex("0x1.fffffep127")
_F32_MID = float.fromhex("0x1.ffffffp127")      # from here on binary32 overflows


@cfunc
def strtof(p, endp):
    """One rounding, decimal -> binary32 (rounding the double of strtod once more is
    wrong next to a midpoint of two floats)."""
    d = _lc.strtod(p, endp)
    if d != d or d in (float("inf"), float("-inf")) or d == 0:
        return d
    try:
        f = _struct.unpack("<f", _struct.pack("<f", d))[0]
    except OverflowError:
        if abs(d) == _F32_MID and abs(_exact(p)) < _Fraction(d if d > 0 else -d):
            return _F32_MAX if d > 0 else -_F32_MAX
        f = float("inf") if d > 0 else float("-inf")
    if f == d or f in (float("inf"), float("-inf")):
        if f != d:
            _lc._set_errno(34)      # ERANGE
        return f
    # neighbours of d in binary32: f and the one on the other side of d
    bits = _struct.unpack("<i", _struct.pack("<f", f))[0]
    away = abs(d) > abs(f)
    g = _struct.unpack("<f", _struct.pack("<i", bits + (1 if away else -1)))[0]
    if abs(g) != float("inf") and _Fraction(d) * 2 == _Fraction(f) + _Fraction(g):
        x = _exact(p)
        if x != _Fraction(d):       # not a tie: the decimal decides
            return max(f, g) if x > _Fraction(d) else min(f, g)
    return f


def _exact(p):
    """The number at p as written, without rounding."""
    t = _lc.strtod_text(p).lower()
    if "x" not in t:
        return _Fraction(_Decimal(t))
    neg, t = t.startswith("-"), t.lstrip("+-")[2:]
    mant, _, ex = t.partition("p")
    ip, _, fp = mant.partition(".")
    x = _Fraction(int(ip + fp or "0", 16)) * _Fraction(2) ** (int(ex or 0) - 4 * len(fp))
    return -x if neg else x


@cfunc
def getenv(name):
    return _lc.getenv(name)


@cfunc
def qsort(base, nmemb, size, cmp):
    _lc.qsort(base, nmemb, size, FN[cmp])


# ---------------------------------------------------------------- string

@cfunc
def strlen(s):
    return len(_cstr(s))


@cfunc
def strcmp(a, b):
    return _cmp(_cstr(a), _cstr(b))


@cfunc
def strncmp(a, b, n):
    return _cmp(_cstr(a)[:n], _cstr(b)[:n])


@cfunc
def strcpy(d, s):
    _mem.write_bytes(d, _cstr(s) + b"\0")
    return d


@cfunc
def strncpy(d, s, n):
    return _lc.strncpy(d, s, n)


@cfunc
def strcat(d, s):
    return _lc.strcat(d, s)


@cfunc
def strncat(d, s, n):
    dl = len(_cstr(d))
    _mem.write_bytes(d + dl, _cstr(s)[:n] + b"\0")
    return d


@cfunc
def strchr(s, c):
    b = _cstr(s)
    c &= 0xFF
    if c == 0:
        return s + len(b)
    i = b.find(bytes([c]))
    return s + i if i >= 0 else 0


@cfunc
def strrchr(s, c):
    return _lc.strrchr(s, c)


@cfunc
def strstr(h, n):
    i = _cstr(h).find(_cstr(n))
    return h + i if i >= 0 else 0


@cfunc
def strspn(s, accept):
    b, acc = _cstr(s), set(_cstr(accept))
    i = 0
    while i < len(b) and b[i] in acc:
        i += 1
    return i


@cfunc
def strcspn(s, reject):
    b, rej = _cstr(s), set(_cstr(reject))
    i = 0
    while i < len(b) and b[i] not in rej:
        i += 1
    return i


@cfunc
def strpbrk(s, accept):
    return _lc.strpbrk(s, accept)


@cfunc
def strdup(s):
    return _lc.strdup(s)


@cfunc
def strndup(s, n):
    return _lc.strndup(s, n)


@cfunc
def strtok(s, delim):
    return _lc.strtok(s, delim)


@cfunc
def strerror(e):
    return _lc.strerror(e)


@cfunc
def memset(d, c, n):
    if n:
        _mem.write_bytes(d, bytes([c & 0xFF]) * n)
    return d


@cfunc
def memcpy(d, s, n):
    if n:
        _mem.write_bytes(d, _mem.read_bytes(s, n))
    return d


memmove = cfunc(memcpy)     # read_bytes copies first: overlap is safe


@cfunc
def memcmp(a, b, n):
    if not n:
        return 0
    return _cmp(_mem.read_bytes(a, n), _mem.read_bytes(b, n))


@cfunc
def memchr(s, c, n):
    return _lc.memchr(s, c, n) if n else 0


# ---------------------------------------------------------------- ctype (C locale)

def _ct(pred):
    def f(c):
        return 1 if 0 <= c < 128 and pred(chr(c)) else 0
    return f


isdigit = cfunc(_ct(str.isdigit))
isalpha = cfunc(_ct(str.isalpha))
isalnum = cfunc(_ct(str.isalnum))
isspace = cfunc(_ct(lambda ch: ch in " \t\n\v\f\r"))
isupper = cfunc(_ct(str.isupper))
islower = cfunc(_ct(str.islower))
isxdigit = cfunc(_ct(lambda ch: ch in "0123456789abcdefABCDEF"))
isprint = cfunc(_ct(lambda ch: 32 <= ord(ch) < 127))
ispunct = cfunc(_ct(lambda ch: 32 < ord(ch) < 127 and not ch.isalnum()))


@cfunc
def toupper(c):
    return c - 32 if 97 <= c <= 122 else c


@cfunc
def tolower(c):
    return c + 32 if 65 <= c <= 90 else c


# ---------------------------------------------------------------- stdio

@cfunc
def printf(fmt, *va):
    return _io.printf(fmt, *va)


@cfunc
def fprintf(f, fmt, *va):
    return _io.fprintf(f, fmt, *va)


@cfunc
def sprintf(d, fmt, *va):
    return _io.sprintf(d, fmt, *va)


@cfunc
def snprintf(d, n, fmt, *va):
    return _io.snprintf(d, n, fmt, *va)


@cfunc
def vprintf(fmt, ap):
    return _io.vprintf(fmt, ap)


@cfunc
def vfprintf(f, fmt, ap):
    return _io.vfprintf(f, fmt, ap)


@cfunc
def vsprintf(d, fmt, ap):
    return _io.vsprintf(d, fmt, ap)


@cfunc
def vsnprintf(d, n, fmt, ap):
    return _io.vsnprintf(d, n, fmt, ap)


@cfunc
def puts(s):
    return _io.puts(s)


@cfunc
def putchar(c):
    return _io.putchar(c)


@cfunc
def fputs(s, f):
    return _io.fputs(s, f)


@cfunc
def fputc(c, f):
    return _io.fputc(c, f)


putc = fputc


@cfunc
def getchar():
    return _io.getchar()


@cfunc
def fgetc(f):
    return _io.fgetc(f)


getc = fgetc


@cfunc
def ungetc(c, f):
    return _io.ungetc(c, f)


@cfunc
def fgets(s, n, f):
    return _io.fgets(s, n, f)


@cfunc
def fopen(path, mode):
    return _io.fopen(path, mode)


@cfunc
def fclose(f):
    return _io.fclose(f)


@cfunc
def fflush(f):
    return _io.fflush(f)


@cfunc
def fread(p, sz, n, f):
    return _io.fread(p, sz, n, f)


@cfunc
def fwrite(p, sz, n, f):
    return _io.fwrite(p, sz, n, f)


@cfunc
def fseek(f, off, whence):
    return _io.fseek(f, off, whence)


@cfunc
def ftell(f):
    return _io.ftell(f)


@cfunc
def rewind(f):
    _io.rewind(f)


@cfunc
def feof(f):
    return _io.feof(f)


@cfunc
def ferror(f):
    return _io.ferror(f)


@cfunc
def remove(path):
    return _lc.remove(path)


# ---------------------------------------------------------------- math (libm)
# libpy.libm has the C99/glibc edge cases (+-0, inf, NaN, errno); a `float` function
# rounds its result to binary32 here, as its C caller expects an f32 value.

from . import libm as _m
import array as _array

_f32a = _array.array("f", [0.0])


def _f32(x):
    _f32a[0] = x
    return _f32a[0]


def _errno(code):
    _lc.set_errno_mem(code)


def _d1(fn):
    def f(x):
        return fn(x, _errno)
    f.__name__ = f.__qualname__ = fn.__name__ + ''
    return f


def _d2(fn):
    def f(x, y):
        return fn(x, y, _errno)
    f.__name__ = f.__qualname__ = fn.__name__ + ''
    return f


def _f1(fn):
    def f(x):
        return _f32(fn(x, _errno))
    f.__name__ = f.__qualname__ = fn.__name__ + "f"
    return f


def _f2(fn):
    def f(x, y):
        return _f32(fn(x, y, _errno))
    f.__name__ = f.__qualname__ = fn.__name__ + "f"
    return f


sin = cfunc(_d1(_m.sin))
cos = cfunc(_d1(_m.cos))
tan = cfunc(_d1(_m.tan))
asin = cfunc(_d1(_m.asin))
acos = cfunc(_d1(_m.acos))
atan = cfunc(_d1(_m.atan))
atan2 = cfunc(_d2(_m.atan2))
sinh = cfunc(_d1(_m.sinh))
cosh = cfunc(_d1(_m.cosh))
tanh = cfunc(_d1(_m.tanh))
exp = cfunc(_d1(_m.exp))
exp2 = cfunc(_d1(_m.exp2))
expm1 = cfunc(_d1(_m.expm1))
log = cfunc(_d1(_m.log))
log10 = cfunc(_d1(_m.log10))
log2 = cfunc(_d1(_m.log2))
log1p = cfunc(_d1(_m.log1p))
pow = cfunc(_d2(_m.pow))
sqrt = cfunc(_d1(_m.sqrt))
cbrt = cfunc(_d1(_m.cbrt))
hypot = cfunc(_d2(_m.hypot))
fabs = cfunc(_d1(_m.fabs))
copysign = cfunc(_d2(_m.copysign))
floor = cfunc(_d1(_m.floor))
ceil = cfunc(_d1(_m.ceil))
trunc = cfunc(_d1(_m.trunc))
round = cfunc(_d1(_m.round))
fmod = cfunc(_d2(_m.fmod))
remainder = cfunc(_d2(_m.remainder))
fmin = cfunc(_d2(_m.fmin))
fmax = cfunc(_d2(_m.fmax))
sinf = cfunc(_f1(_m.sin))
cosf = cfunc(_f1(_m.cos))
tanf = cfunc(_f1(_m.tan))
atanf = cfunc(_f1(_m.atan))
atan2f = cfunc(_f2(_m.atan2))
expf = cfunc(_f1(_m.exp))
logf = cfunc(_f1(_m.log))
powf = cfunc(_f2(_m.pow))
sqrtf = cfunc(_f1(_m.sqrt))
fabsf = cfunc(_f1(_m.fabs))
floorf = cfunc(_f1(_m.floor))
ceilf = cfunc(_f1(_m.ceil))
roundf = cfunc(_f1(_m.round))
truncf = cfunc(_f1(_m.trunc))
fmodf = cfunc(_f2(_m.fmod))


@cfunc
def ldexp(x, e):
    return _m.ldexp(x, e, _errno)


ldexpl = ldexp


@cfunc
def frexp(x, ep):
    m, e = _m.frexp_pair(x)
    _mem.write_bytes(ep, (e & 0xFFFFFFFF).to_bytes(4, "little"))
    return m


@cfunc
def modf(x, ip):
    frac, integ = _m.modf_pair(x)
    _mem.write_bytes(ip, __import__("struct").pack("<d", integ))
    return frac


# ---------------------------------------------------------------- unistd, fcntl, time

@cfunc
def open(path, flags, *va):
    return _lc.open(path, flags, va[0] if va else 0)


@cfunc
def close(fd):
    return _lc.close(fd)


@cfunc
def read(fd, buf, n):
    return _lc.read(fd, buf, n)


@cfunc
def write(fd, buf, n):
    return _lc.write(fd, buf, n)


@cfunc
def lseek(fd, off, whence):
    return _lc.lseek(fd, off, whence)


@cfunc
def fdopen(fd, mode):
    return _lc.fdopen(fd, mode)


@cfunc
def unlink(path):
    return _lc.unlink(path)


@cfunc
def getcwd(buf, size):
    return _lc.getcwd(buf, size)


@cfunc
def realpath(path, resolved):
    return _lc.realpath(path, resolved)


@cfunc
def execvp(file, argv):
    return _lc.execvp(file, argv)


@cfunc
def time(tloc):
    return _lc.time(tloc)


@cfunc
def localtime(timep):
    return _lc.localtime(timep)


@cfunc
def gettimeofday(tv, tz):
    return _lc.gettimeofday(tv, tz)


# ---------------------------------------------------------------- setjmp / longjmp
# pygen materializes setjmp itself (tools/pymat.py, setjmp_frame): an activation of a
# function with setjmp registers here while it runs; setjmp saves (activation, resume
# state, stack pointer) in the jmp_buf; longjmp raises LongJmp, which that activation
# catches.  ISO C 7.13.2.1: a longjmp to a function that has returned, or with a jmp_buf
# no setjmp filled, is UB, and traps.

from .libc import LongJmp

_sj_live: set = set()
_sj_last = 0


def _trap(msg):
    _io.flush_out()
    sys.stderr.write(f"pygen: {msg}\n")
    sys.stderr.flush()
    raise _Exit(134)


def sj_enter():
    global _sj_last
    _sj_last += 1
    _sj_live.add(_sj_last)
    return _sj_last


def sj_leave(a):
    _sj_live.discard(a)


def sj_save(env, a, state, sp):
    _mem.write_bytes(env, a.to_bytes(8, "little") + state.to_bytes(8, "little")
                     + (sp & _M64).to_bytes(8, "little"))


def sj_catch(e, a):
    """(resume state, stack pointer, value) if `e` jumps to activation `a`; else re-raise."""
    b = _mem.read_bytes(e.buf, 24)
    if int.from_bytes(b[:8], "little") != a:
        raise e
    return int.from_bytes(b[8:16], "little"), int.from_bytes(b[16:], "little"), e.val


@cfunc
def longjmp(env, val):
    a = int.from_bytes(_mem.read_bytes(env, 8), "little")
    if a not in _sj_live:
        _trap("longjmp to a setjmp whose function has returned, or to a jmp_buf no setjmp "
              "filled (UB, ISO C 7.13.2.1)" if a else
              "longjmp with a jmp_buf no setjmp filled (UB, ISO C 7.13.2.1)")
    raise LongJmp(env, val)


_longjmp = cfunc(longjmp)
siglongjmp = longjmp


@cfunc
def setjmp(env):
    _trap("setjmp called through a pointer (UB, ISO C 7.13.1.1: setjmp is a macro)")


_setjmp = setjmp
sigsetjmp = setjmp


# ---------------------------------------------------------------- errno, assert

@cfunc
def __errno_location():
    return _lc.errno_location()


@cfunc
def __cpyast_assert_fail(file, line, expr):
    _io.flush_out()
    sys.stderr.write(f"{_cstr(file).decode('utf-8', 'replace')}:{line}: assertion "
                     f"'{_cstr(expr).decode('utf-8', 'replace')}' failed\n")
    raise _Exit(134)
