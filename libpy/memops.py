"""Memory access intrinsics, owned by the memory (FlatMemory) — LibPy.

The typed views of `FlatMemory` (M.i8 ... M.f64) are private to LibPy: generated code
reaches memory only through these intrinsics. A materializer may substitute the body of
an inline intrinsic at the call site (see libpy.abi.abi_text); otherwise it calls them.

`M` is the process-wide FlatMemory, bound by ProcessRuntime (bind()).

Contracts (FlatMemory):
- aligned `ld_*` / `st_*`: the address is a multiple of the type size (proved or checked
  by the compiler); the view index is `a >> log2(size)`.
- unaligned `ldu_*` / `stu_*`: packed fields, immediate *(T*)(p+k), __unaligned pointers.
- integer stores (`st_*`, `stu_*`) reduce the value modulo 2^N into the C type's range
  (C conversion on assignment); ASTIR passes unconverted values to the store. `asg_*`
  (PCCIR assignment-as-expression) receives values already converted and does not.
"""

from __future__ import annotations

from .abi import intrinsic, pure

M = None
_ABI_HASH = None


def abi_hash() -> str:
    """Identity of this intrinsic table (see libpy.abi.abi_text): hash of this file."""
    global _ABI_HASH
    if _ABI_HASH is None:
        from .abi import source_hash
        _ABI_HASH = source_hash([__spec__.loader.get_data(__file__)])
    return _ABI_HASH


def bind(mem) -> None:
    """Attach the process FlatMemory (called by ProcessRuntime)."""
    global M
    M = mem


# ---------- Aligned loads & stores ----------

@pure
@intrinsic("ld.i8", mode="inline")
def ld_i8(a):
    return M.i8[a]

@pure
@intrinsic("ld.u8", mode="inline")
def ld_u8(a):
    return M.buf[a]

@pure
@intrinsic("ld.i16", mode="inline")
def ld_i16(a):
    return M.i16[a >> 1]

@pure
@intrinsic("ld.u16", mode="inline")
def ld_u16(a):
    return M.u16[a >> 1]

@pure
@intrinsic("ld.i32", mode="inline")
def ld_i32(a):
    return M.i32[a >> 2]

@pure
@intrinsic("ld.u32", mode="inline")
def ld_u32(a):
    return M.u32[a >> 2]

@pure
@intrinsic("ld.i64", mode="inline")
def ld_i64(a):
    return M.i64[a >> 3]

@pure
@intrinsic("ld.u64", mode="inline")
def ld_u64(a):
    return M.u64[a >> 3]

@pure
@intrinsic("ld.f32", mode="inline")
def ld_f32(a):
    return M.f32[a >> 2]

@pure
@intrinsic("ld.f64", mode="inline")
def ld_f64(a):
    return M.f64[a >> 3]

@intrinsic("st.i8", mode="inline")
def st_i8(a, v):
    M.i8[a] = ((v + 0x80) & 0xFF) - 0x80

@intrinsic("st.u8", mode="inline")
def st_u8(a, v):
    M.buf[a] = v & 0xFF

@intrinsic("st.i16", mode="inline")
def st_i16(a, v):
    M.i16[a >> 1] = ((v + 0x8000) & 0xFFFF) - 0x8000

@intrinsic("st.u16", mode="inline")
def st_u16(a, v):
    M.u16[a >> 1] = v & 0xFFFF

@intrinsic("st.i32", mode="inline")
def st_i32(a, v):
    M.i32[a >> 2] = ((v + 0x80000000) & 0xFFFFFFFF) - 0x80000000

@intrinsic("st.u32", mode="inline")
def st_u32(a, v):
    M.u32[a >> 2] = v & 0xFFFFFFFF

@intrinsic("st.i64", mode="inline")
def st_i64(a, v):
    M.i64[a >> 3] = ((v + 0x8000000000000000) & 0xFFFFFFFFFFFFFFFF) - 0x8000000000000000

@intrinsic("st.u64", mode="inline")
def st_u64(a, v):
    M.u64[a >> 3] = v & 0xFFFFFFFFFFFFFFFF

@intrinsic("st.f32", mode="inline")
def st_f32(a, v):
    M.f32[a >> 2] = v

@intrinsic("st.f64", mode="inline")
def st_f64(a, v):
    M.f64[a >> 3] = v

@pure
@intrinsic("ld.bool", mode="inline")
def ld_bool(a):
    return 1 if M.buf[a] else 0


@intrinsic("st.bool", mode="inline")
def st_bool(a, v):
    M.buf[a] = 1 if v else 0




# ---------- Unaligned loads & stores ----------

@pure
@intrinsic("ldu.i8", mode="inline")
def ldu_i8(a):
    return M.rd_u_i8(a)

@pure
@intrinsic("ldu.u8", mode="inline")
def ldu_u8(a):
    return M.rd_u_u8(a)

@pure
@intrinsic("ldu.i16", mode="inline")
def ldu_i16(a):
    return M.rd_u_i16(a)

@pure
@intrinsic("ldu.u16", mode="inline")
def ldu_u16(a):
    return M.rd_u_u16(a)

@pure
@intrinsic("ldu.i32", mode="inline")
def ldu_i32(a):
    return M.rd_u_i32(a)

@pure
@intrinsic("ldu.u32", mode="inline")
def ldu_u32(a):
    return M.rd_u_u32(a)

@pure
@intrinsic("ldu.i64", mode="inline")
def ldu_i64(a):
    return M.rd_u_i64(a)

@pure
@intrinsic("ldu.u64", mode="inline")
def ldu_u64(a):
    return M.rd_u_u64(a)

@pure
@intrinsic("ldu.f32", mode="inline")
def ldu_f32(a):
    return M.rd_u_f32(a)

@pure
@intrinsic("ldu.f64", mode="inline")
def ldu_f64(a):
    return M.rd_u_f64(a)

@intrinsic("stu.i8", mode="inline")
def stu_i8(a, v):
    M.wr_u_i8(a, ((v + 0x80) & 0xFF) - 0x80)

@intrinsic("stu.u8", mode="inline")
def stu_u8(a, v):
    M.wr_u_u8(a, v & 0xFF)

@intrinsic("stu.i16", mode="inline")
def stu_i16(a, v):
    M.wr_u_i16(a, ((v + 0x8000) & 0xFFFF) - 0x8000)

@intrinsic("stu.u16", mode="inline")
def stu_u16(a, v):
    M.wr_u_u16(a, v & 0xFFFF)

@intrinsic("stu.i32", mode="inline")
def stu_i32(a, v):
    M.wr_u_i32(a, ((v + 0x80000000) & 0xFFFFFFFF) - 0x80000000)

@intrinsic("stu.u32", mode="inline")
def stu_u32(a, v):
    M.wr_u_u32(a, v & 0xFFFFFFFF)

@intrinsic("stu.i64", mode="inline")
def stu_i64(a, v):
    M.wr_u_i64(a, ((v + 0x8000000000000000) & 0xFFFFFFFFFFFFFFFF) - 0x8000000000000000)

@intrinsic("stu.u64", mode="inline")
def stu_u64(a, v):
    M.wr_u_u64(a, v & 0xFFFFFFFFFFFFFFFF)

@intrinsic("stu.f32", mode="inline")
def stu_f32(a, v):
    M.wr_u_f32(a, v)

@intrinsic("stu.f64", mode="inline")
def stu_f64(a, v):
    M.wr_u_f64(a, v)

@pure
@intrinsic("ldu.bool", mode="inline")
def ldu_bool(a):
    return 1 if M.rd_u_u8(a) else 0


@intrinsic("stu.bool", mode="inline")
def stu_bool(a, v):
    M.wr_u_u8(a, 1 if v else 0)




# ---------- Assignment as expression (returns the stored value) ----------

@intrinsic("asg.i8", mode="call")
def asg_i8(a, v):
    M.wr_u_i8(a, v)
    return v

@intrinsic("asg.u8", mode="call")
def asg_u8(a, v):
    M.wr_u_u8(a, v)
    return v

@intrinsic("asg.i16", mode="call")
def asg_i16(a, v):
    M.wr_u_i16(a, v)
    return v

@intrinsic("asg.u16", mode="call")
def asg_u16(a, v):
    M.wr_u_u16(a, v)
    return v

@intrinsic("asg.i32", mode="call")
def asg_i32(a, v):
    M.wr_u_i32(a, v)
    return v

@intrinsic("asg.u32", mode="call")
def asg_u32(a, v):
    M.wr_u_u32(a, v)
    return v

@intrinsic("asg.i64", mode="call")
def asg_i64(a, v):
    M.wr_u_i64(a, v)
    return v

@intrinsic("asg.u64", mode="call")
def asg_u64(a, v):
    M.wr_u_u64(a, v)
    return v

@intrinsic("asg.f32", mode="call")
def asg_f32(a, v):
    M.wr_u_f32(a, v)
    return v

@intrinsic("asg.f64", mode="call")
def asg_f64(a, v):
    M.wr_u_f64(a, v)
    return v


# ---------- Raw byte ranges ----------


@intrinsic("mem.copy", mode="call")
def mem_copy(d, s, k):
    M.buf[d:d + k] = M.buf[s:s + k]
    return d


@pure
@intrinsic("mem.slice", mode="inline")
def mem_slice(a, k):
    return bytes(M.buf[a:a + k])


@intrinsic("mem.put_bytes", mode="inline")
def mem_put_bytes(a, b, v):
    M.buf[a:b] = v


@intrinsic("mem.put_raw", mode="inline")
def mem_put_raw(a, b, v):
    M.buf[a:b] = bytes(v)


# ---------- Pointer-typed aliases (a pointer is a u64 address) ----------

ld_ptr = ld_u64
st_ptr = st_u64
ldu_ptr = ldu_u64
stu_ptr = stu_u64
