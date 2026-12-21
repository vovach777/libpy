"""LibPy process-wide shared runtime (dynamic linking via sys.modules).

When multiple C-to-Python modules (from otcc_py, cpyast, or pcc) are imported
in the same Python process, `get_runtime()` returns the single shared
`ProcessRuntime` registered in `sys.modules["libpy._process"]`:
- one shared flat memory + TLSF heap,
- one shared Stdio (stdout/stderr buffers + FILE* table),
- one shared Libc (time/unistd/scanf/strtok),
- one shared Libm (glibc x86-64 math + errno).
"""

from __future__ import annotations

import os
import struct
import sys
import types

try:
    import mmap
except ImportError:
    mmap = None  # type: ignore[assignment]

from . import memops
from .alloc import TLSFHeap
from .libc import Libc
from .libm import Libm
from .stdio import Stdio

_PROCESS_KEY = "libpy._process"
_S_I16 = struct.Struct("<h")
_S_U16 = struct.Struct("<H")
_S_I32 = struct.Struct("<i")
_S_U32 = struct.Struct("<I")
_S_I64 = struct.Struct("<q")
_S_U64 = struct.Struct("<Q")
_S_F32 = struct.Struct("<f")
_S_F64 = struct.Struct("<d")

_ZERO_CHUNK = b"\x00" * (1 << 16)


def _probe_mmap_resize() -> bool:
    if not sys.platform.startswith("linux") or mmap is None:
        return False
    try:
        mm = mmap.mmap(-1, 1 << 16, flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS)
        try:
            mm.resize(1 << 17)
        finally:
            mm.close()
        return True
    except (AttributeError, OSError, ValueError, BufferError, SystemError):
        return False


_MMAP_SUPPORTED = _probe_mmap_resize()


def _pow2(n: int) -> int:
    """Round up to a power of two, minimum 2^20 (1 MiB)."""
    if n <= (1 << 20):
        return 1 << 20
    return 1 << (n - 1).bit_length()


class MemoryFault(RuntimeError):
    """Analog of SIGSEGV raised on out-of-bounds memory access."""

    def __init__(self, msg: str, addr: int = 0, size: int = 0, exit_code: int = 139):
        super().__init__(msg)
        self.addr = addr
        self.size = size
        self.exit_code = exit_code


class FlatMemory:
    """Flat process memory adapter (anonymous MAP_PRIVATE mmap with resize, or bytearray fallback).

    Initial size is a power of two >= 2^20; growth is x1.5 rounded up to 64 KiB.
    Views live exclusively as attributes on FlatMemory (M.i32, M.buf, etc.).

    Store contract:
    - Narrowing/unsigned wrap to the target C type is ALWAYS performed by the compiler
      at the store site (never inside primitives).
    - Primitives (memoryview slots, buf[p], wr_u_*) NEVER mask values; Python's native
      ValueError / struct.error catches compiler bugs or signed UB overflows.
    - rd_u_* / wr_u_* are emitted ONLY for packed struct fields, immediate *(T*)(p+k),
      and VT_UNALIGNED / ATTR_MISALIGN pointers (not arbitrary pointers).
    """

    __slots__ = (
        "buf",
        "backend",
        "_base",
        "i8",
        "i16",
        "u16",
        "i32",
        "u32",
        "i64",
        "u64",
        "f32",
        "f64",
        "_on_error",
    )

    def __init__(self, initial_size: int = 1 << 20, on_error=None, backend: str | None = None):
        size = _pow2(initial_size)
        if backend is None:
            env_backend = os.environ.get("LIBPY_MEM_BACKEND", "").strip().lower()
            backend = env_backend if env_backend else ("mmap" if _MMAP_SUPPORTED else "bytearray")
        if backend == "mmap":
            if not sys.platform.startswith("linux") or mmap is None:
                self.buf = bytearray(size)
                self.backend = "bytearray"
            else:
                try:
                    self.buf = mmap.mmap(-1, size, flags=mmap.MAP_PRIVATE | mmap.MAP_ANONYMOUS)
                    self.backend = "mmap"
                except (AttributeError, OSError, ValueError, BufferError, SystemError):
                    self.buf = bytearray(size)
                    self.backend = "bytearray"
        elif backend == "bytearray":
            self.buf = bytearray(size)
            self.backend = "bytearray"
        else:
            raise ValueError(f"unsupported FlatMemory backend: {backend!r}")
        self._base = None
        self.i8 = None
        self.i16 = None
        self.u16 = None
        self.i32 = None
        self.u32 = None
        self.i64 = None
        self.u64 = None
        self.f32 = None
        self.f64 = None
        self._on_error = on_error
        self._build_views()

    def _build_views(self) -> None:
        base = memoryview(self.buf)
        self._base = base
        self.i8 = base.cast("b")
        self.i16 = base.cast("h")
        self.u16 = base.cast("H")
        self.i32 = base.cast("i")
        self.u32 = base.cast("I")
        self.i64 = base.cast("q")
        self.u64 = base.cast("Q")
        self.f32 = base.cast("f")
        self.f64 = base.cast("d")

    def _release_views(self) -> None:
        for attr in ("i8", "i16", "u16", "i32", "u32", "i64", "u64", "f32", "f64"):
            mv = getattr(self, attr)
            setattr(self, attr, None)
            if mv is not None:
                mv.release()
        if self._base is not None:
            self._base.release()
            self._base = None

    def close(self) -> None:
        self._release_views()
        if self.backend == "mmap" and self.buf is not None and not self.buf.closed:
            self.buf.close()

    def get_buf(self):
        return self.buf

    def reserve(self, need: int) -> bool:
        cur = len(self.buf)
        if need <= cur:
            return True
        nl = cur * 3 // 2
        if nl < need:
            nl = need
        nl = (nl + 0xFFFF) & ~0xFFFF
        self._release_views()
        if self.backend == "mmap":
            try:
                self.buf.resize(nl)
            except (OSError, ValueError, MemoryError, BufferError, SystemError):
                self._build_views()
                return False
        else:
            try:
                rem = nl - cur
                chunk = _ZERO_CHUNK
                clen = len(chunk)
                while rem >= clen:
                    self.buf.extend(chunk)
                    rem -= clen
            except (MemoryError, BufferError, OverflowError):
                del self.buf[cur:]
                self._build_views()
                return False
        self._build_views()
        return True

    def _segfault(self, op: str, p: int, size: int = 0) -> None:
        msg = f"SIGSEGV: {op} out of bounds at 0x{p:x} (size={size}, buf_len=0x{len(self.buf):x})"
        if self._on_error is not None:
            self._on_error(msg)
        raise MemoryFault(msg, addr=p, size=size, exit_code=139)

    def read_cstr(self, p: int) -> bytes:
        p = int(p)
        buf = self.buf
        n = len(buf)
        if p <= 0 or p >= n:
            self._segfault("read_cstr", p, 1)
        e = buf.find(b"\0", p)
        if e < 0:
            self._segfault("read_cstr(unterminated)", p, n - p)
        return bytes(buf[p:e])

    def read_bytes(self, p: int, n: int) -> bytes:
        p = int(p)
        n = int(n)
        if n < 0 or p < 0 or (n > 0 and p == 0) or p + n > len(self.buf):
            self._segfault("read_bytes", p, n)
        return bytes(self.buf[p : p + n])

    def write_bytes(self, p: int, data: bytes) -> None:
        p = int(p)
        n = len(data)
        end = p + n
        if p < 0 or (n > 0 and p == 0) or end > len(self.buf):
            self._segfault("write_bytes", p, n)
        self.buf[p:end] = data

    def write_f64(self, p: int, v: float) -> None:
        _S_F64.pack_into(self.buf, p, v)

    def write_i32(self, p: int, v: int) -> None:
        _S_I32.pack_into(self.buf, p, v)

    # Unaligned load/store primitives (ONLY for packed fields, *(T*)(p+k), and VT_UNALIGNED)
    def rd_u_i8(self, p: int) -> int:
        return self.i8[p]

    def wr_u_i8(self, p: int, v: int) -> None:
        self.i8[p] = v

    def rd_u_u8(self, p: int) -> int:
        return self.buf[p]

    def wr_u_u8(self, p: int, v: int) -> None:
        self.buf[p] = v

    def rd_u_i16(self, p: int) -> int:
        return _S_I16.unpack_from(self.buf, p)[0]

    def wr_u_i16(self, p: int, v: int) -> None:
        _S_I16.pack_into(self.buf, p, v)

    def rd_u_u16(self, p: int) -> int:
        return _S_U16.unpack_from(self.buf, p)[0]

    def wr_u_u16(self, p: int, v: int) -> None:
        _S_U16.pack_into(self.buf, p, v)

    def rd_u_i32(self, p: int) -> int:
        return _S_I32.unpack_from(self.buf, p)[0]

    def wr_u_i32(self, p: int, v: int) -> None:
        _S_I32.pack_into(self.buf, p, v)

    def rd_u_u32(self, p: int) -> int:
        return _S_U32.unpack_from(self.buf, p)[0]

    def wr_u_u32(self, p: int, v: int) -> None:
        _S_U32.pack_into(self.buf, p, v)

    def rd_u_i64(self, p: int) -> int:
        return _S_I64.unpack_from(self.buf, p)[0]

    def wr_u_i64(self, p: int, v: int) -> None:
        _S_I64.pack_into(self.buf, p, v)

    def rd_u_u64(self, p: int) -> int:
        return _S_U64.unpack_from(self.buf, p)[0]

    def wr_u_u64(self, p: int, v: int) -> None:
        _S_U64.pack_into(self.buf, p, v)

    def rd_u_f32(self, p: int) -> float:
        return _S_F32.unpack_from(self.buf, p)[0]

    def wr_u_f32(self, p: int, v: float) -> None:
        _S_F32.pack_into(self.buf, p, v)

    def rd_u_f64(self, p: int) -> float:
        return _S_F64.unpack_from(self.buf, p)[0]

    def wr_u_f64(self, p: int, v: float) -> None:
        _S_F64.pack_into(self.buf, p, v)


class ProcessRuntime:
    """Single shared C runtime instance for a Python process."""

    __slots__ = ("mem", "heap", "stdio", "libc", "libm", "errno", "mlong")

    def __init__(
        self,
        mem=None,
        *,
        brk: int = 65536,
        mlong: int = 64,
        line_buffered: bool | None = None,
        stdin_stream=None,
        on_error=None,
        track_live: bool = False,
    ):
        self.mem = mem if mem is not None else FlatMemory(on_error=on_error)
        memops.bind(self.mem)
        self.mlong = mlong
        self.errno = 0
        self.heap = TLSFHeap(self.mem.get_buf, self.mem.reserve, brk=brk, track_live=track_live)
        self.stdio = Stdio(
            self.mem.read_cstr,
            self.mem.read_bytes,
            self.mem.write_bytes,
            mlong=mlong,
            stdin_stream=stdin_stream if stdin_stream is not None else sys.stdin.buffer,
            line_buffered=line_buffered,
            on_error=on_error,
            set_errno=self.set_errno,
        )
        self.libc = Libc(
            self.stdio,
            self.mem.read_cstr,
            self.mem.read_bytes,
            self.mem.write_bytes,
            self.heap.malloc,
            self.heap.malloc,
            os._exit,
            set_errno=self.set_errno,
        )
        self.libm = Libm(
            write_f64=getattr(self.mem, "write_f64", None),
            write_i32=getattr(self.mem, "write_i32", None),
            on_errno=self.set_errno,
        )

    def set_errno(self, code: int) -> None:
        self.errno = int(code)
        self.libc.set_errno_mem(self.errno)

    def alloc_static(self, size: int) -> int:
        p = self.heap.malloc(size)
        if p and size > 0:
            self.mem.write_bytes(p, bytes(size))
        return p


def get_runtime(**kwargs) -> ProcessRuntime:
    """Return the process-wide ProcessRuntime, creating it on first call."""
    mod = sys.modules.get(_PROCESS_KEY)
    if mod is not None and hasattr(mod, "runtime"):
        return mod.runtime
    rt = ProcessRuntime(**kwargs)
    holder = types.ModuleType(_PROCESS_KEY)
    holder.runtime = rt  # type: ignore[attr-defined]
    sys.modules[_PROCESS_KEY] = holder
    return rt


def reset_runtime() -> None:
    """Clear the process-wide singleton (for isolated unit tests)."""
    mod = sys.modules.pop(_PROCESS_KEY, None)
    if mod is not None and hasattr(mod, "runtime"):
        mod.runtime.mem.close()
