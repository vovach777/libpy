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


class FlatMemory:
    """Default flat bytearray memory adapter with geometric x1.5 growth,
    isolated aligned memoryview slots (i8..f64), unaligned Struct helpers, and legacy hooks."""

    __slots__ = (
        "buf",
        "_base",
        "_slices",
        "i8",
        "i16",
        "u16",
        "i32",
        "u32",
        "i64",
        "u64",
        "f32",
        "f64",
        "_on_before_grow",
        "_on_after_grow",
    )

    def __init__(self, initial_size: int = 1 << 20):
        self.buf = bytearray(initial_size)
        self._base = None
        self._slices: list = []
        self.i8 = None
        self.i16 = None
        self.u16 = None
        self.i32 = None
        self.u32 = None
        self.i64 = None
        self.u64 = None
        self.f32 = None
        self.f64 = None
        self._on_before_grow: list = []
        self._on_after_grow: list = []
        self._build_views()

    def _build_views(self) -> None:
        base = memoryview(self.buf)
        n = len(self.buf)
        slices: list = []

        def cast_aligned(fmt: str, sz: int):
            rem = n % sz
            if rem:
                sl = base[: n - rem]
                slices.append(sl)
                return sl.cast(fmt)
            return base.cast(fmt)

        self._base = base
        self._slices = slices
        self.i8 = base.cast("b")
        self.i16 = cast_aligned("h", 2)
        self.u16 = cast_aligned("H", 2)
        self.i32 = cast_aligned("i", 4)
        self.u32 = cast_aligned("I", 4)
        self.i64 = cast_aligned("q", 8)
        self.u64 = cast_aligned("Q", 8)
        self.f32 = cast_aligned("f", 4)
        self.f64 = cast_aligned("d", 8)

    def _release_views(self) -> None:
        for attr in ("i8", "i16", "u16", "i32", "u32", "i64", "u64", "f32", "f64"):
            mv = getattr(self, attr)
            setattr(self, attr, None)
            if mv is not None:
                mv.release()
        for sl in reversed(self._slices):
            sl.release()
        self._slices.clear()
        if self._base is not None:
            self._base.release()
            self._base = None

    def add_grow_hooks(self, before_grow, after_grow) -> None:
        if before_grow is not None:
            self._on_before_grow.append(before_grow)
        if after_grow is not None:
            self._on_after_grow.append(after_grow)

    def get_buf(self) -> bytearray:
        return self.buf

    def reserve(self, need: int) -> bool:
        cur = len(self.buf)
        if need <= cur:
            return True
        nl = cur * 3 // 2
        if nl < need:
            nl = need
        nl = (nl + 7) & ~7
        for fn in self._on_before_grow:
            fn()
        self._release_views()
        self.buf.extend(bytes(nl - cur))
        self._build_views()
        for fn in self._on_after_grow:
            fn()
        return True

    def read_cstr(self, p: int) -> bytes:
        if not p:
            return b""
        buf = self.buf
        e = buf.find(0, p)
        return bytes(buf[p : e if e >= 0 else len(buf)])

    def read_bytes(self, p: int, n: int) -> bytes:
        return bytes(self.buf[p : p + n])

    def write_bytes(self, p: int, data: bytes) -> None:
        end = p + len(data)
        if end > len(self.buf):
            self.reserve(end)
        self.buf[p:end] = data

    def write_f64(self, p: int, v: float) -> None:
        _S_F64.pack_into(self.buf, p, v)

    def write_i32(self, p: int, v: int) -> None:
        _S_I32.pack_into(self.buf, p, v)

    # Unaligned load/store primitives (__builtin_unaligned_rd / __builtin_unaligned_wr)
    def rd_u_i8(self, p: int) -> int:
        return self.i8[p]

    def wr_u_i8(self, p: int, v: int) -> None:
        self.i8[p] = v

    def rd_u_u8(self, p: int) -> int:
        return self.buf[p]

    def wr_u_u8(self, p: int, v: int) -> None:
        self.buf[p] = v & 0xFF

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
        self.mem = mem if mem is not None else FlatMemory()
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
    sys.modules.pop(_PROCESS_KEY, None)
