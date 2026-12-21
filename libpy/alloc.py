"""LibPy TLSF heap allocator (O(1) bitmap-segregated bins with coalescing).

Based on Argon's TLSF v9.0 (otcc_py 4bd56ee):
- Payloads aligned to ALIGN = 8 bytes (the target MAX_ALIGN / _Alignof(max_align_t)),
  with an 8-byte header storing the total block size (u64 LE); blocks are multiples of 8.
- `memalign()` for alignments above ALIGN (power of two).
- Exact O(1) bin lookup via Python int bitmask (`_bm`).
- Immediate backward and forward coalescing on `free()`.
- Top-of-heap `_brk` shrink when freeing the last block.
- In-place shrink/grow support in `realloc()`.
- Decoupled from memory layout via `(get_buf, reserve)` callbacks.
"""

from __future__ import annotations

import struct

_S_U64 = struct.Struct("<Q")
_PACK_U64 = _S_U64.pack_into
_UNPACK_U64 = _S_U64.unpack_from


ALIGN = 8          # payload alignment and block granularity (target MAX_ALIGN)
_HDR = 8           # header: total block size (u64)
_MINBLK = 16       # header + smallest payload
_NSMALL = (256 >> 3) - 2   # exact-size bins for blocks < 256 (16, 24, ..., 248)


def _fbin(sz: int) -> int:
    if sz < 256:
        return (sz >> 3) - 2
    fl = sz.bit_length() - 1
    return _NSMALL + ((fl - 8) << 3) + ((sz >> (fl - 3)) & 7)


class TLSFHeap:
    """Two-Level Segregated Fit allocator over a flat growable bytearray."""

    __slots__ = ("_get_buf", "_reserve", "_brk", "_bm", "_fb", "_fs", "_fe", "_live")

    def __init__(self, get_buf, reserve, brk: int = 16, track_live: bool = False):
        self._get_buf = get_buf
        self._reserve = reserve
        self._brk = (brk + 7) & ~7
        if self._brk < 8:
            self._brk = 8
        self._bm = 0
        self._fb: dict[int, dict[int, int]] = {}
        self._fs: dict[int, int] = {}
        self._fe: dict[int, int] = {}
        self._live: dict[int, int] | None = {} if track_live else None

    @property
    def brk(self) -> int:
        return self._brk

    def set_brk(self, brk: int) -> None:
        a = (brk + 7) & ~7
        if a > self._brk:
            self._brk = a

    def _fadd(self, blk: int, tot: int) -> None:
        self._fs[blk] = tot
        self._fe[blk + tot] = blk
        i = _fbin(tot)
        b = self._fb.get(i)
        if b is None:
            self._fb[i] = {blk: 1}
        else:
            b[blk] = 1
        self._bm |= 1 << i

    def _fdel(self, blk: int, tot: int) -> None:
        del self._fs[blk]
        del self._fe[blk + tot]
        i = _fbin(tot)
        b = self._fb[i]
        del b[blk]
        if not b:
            self._bm &= ~(1 << i)

    def malloc(self, n: int) -> int:
        n = int(n)
        if n < 0:
            return 0
        tot = ((n + 7) & ~7) + _HDR if n > 0 else _MINBLK
        if tot < 256:
            si = (tot >> 3) - 2
        else:
            fl = tot.bit_length() - 1
            si = _fbin(tot + (1 << (fl - 3)) - 1)
        m = self._bm >> si
        if m:
            bi = si + (m & -m).bit_length() - 1
            b = self._fb[bi]
            blk = b.popitem()[0]
            if not b:
                self._bm &= ~(1 << bi)
            ftot = self._fs.pop(blk)
            del self._fe[blk + ftot]
            rem = ftot - tot
            if rem >= _MINBLK:
                self._fadd(blk + tot, rem)
                ftot = tot
            buf = self._get_buf()
            _PACK_U64(buf, blk, ftot)
            p = blk + _HDR
            if self._live is not None:
                self._live[p] = n
            return p
        need = self._brk + tot
        if not self._reserve(need):
            return 0
        blk = self._brk
        buf = self._get_buf()
        _PACK_U64(buf, blk, tot)
        self._brk = need
        p = blk + _HDR
        if self._live is not None:
            self._live[p] = n
        return p

    def memalign(self, align: int, n: int) -> int:
        """Block of `n` bytes aligned to `align` (power of two). For align <= ALIGN this is
        malloc(); above it, the leading slack is split off and returned to the free lists,
        so the result is an ordinary block that free()/realloc() accept."""
        align = int(align)
        if align <= ALIGN:
            return self.malloc(n)
        if align & (align - 1):
            return 0
        p = self.malloc(int(n) + align + _MINBLK)
        if not p:
            return 0
        q = (p + align - 1) & -align
        if q != p and q - p < _MINBLK:
            q += align
        if q == p:
            return p
        gap = q - p
        buf = self._get_buf()
        blk = p - _HDR
        tot = _UNPACK_U64(buf, blk)[0]
        _PACK_U64(buf, blk, gap)              # leading slack: its own block
        _PACK_U64(buf, q - _HDR, tot - gap)   # aligned block
        if self._live is not None:
            self._live[q] = int(n)
        self.free(p)
        return q

    def calloc(self, nmemb: int, sz: int) -> int:
        tot = int(nmemb) * int(sz)
        if tot < 0:
            return 0
        p = self.malloc(tot)
        if p and tot > 0:
            buf = self._get_buf()
            buf[p : p + tot] = bytes(tot)
        return p

    def free(self, p: int) -> None:
        if not p:
            return
        if self._live is not None:
            if p not in self._live:
                return
            del self._live[p]
        blk = p - _HDR
        buf = self._get_buf()
        if blk < 0 or blk + 8 > len(buf):
            return
        tot = _UNPACK_U64(buf, blk)[0]
        if tot < _MINBLK or (tot & 7):
            return
        pb = self._fe.get(blk)
        if pb is not None:
            pt = self._fs[pb]
            self._fdel(pb, pt)
            blk = pb
            tot += pt
        nb = blk + tot
        nt = self._fs.get(nb)
        if nt is not None:
            self._fdel(nb, nt)
            tot += nt
        if blk + tot == self._brk:
            self._brk = blk
        else:
            self._fadd(blk, tot)

    def usable_size(self, p: int) -> int:
        if not p:
            return 0
        blk = p - _HDR
        buf = self._get_buf()
        if blk < 0 or blk + 8 > len(buf):
            return 0
        tot = _UNPACK_U64(buf, blk)[0]
        return tot - _HDR if tot >= _HDR else 0

    def realloc(self, p: int, n: int) -> int:
        n = int(n)
        if not p:
            return self.malloc(n)
        if n <= 0:
            self.free(p)
            return 0
        blk = p - _HDR
        buf = self._get_buf()
        tot = _UNPACK_U64(buf, blk)[0]
        need_tot = ((n + 7) & ~7) + _HDR
        if need_tot <= tot:
            rem = tot - need_tot
            if rem >= _MINBLK:
                _PACK_U64(buf, blk, need_tot)
                split = blk + need_tot
                nb = blk + tot
                nt = self._fs.get(nb)
                if nt is not None:
                    self._fdel(nb, nt)
                    rem += nt
                if split + rem == self._brk:
                    self._brk = split
                else:
                    self._fadd(split, rem)
            if self._live is not None:
                self._live[p] = n
            return p
        # Try in-place expansion into adjacent free block or top-of-heap
        nb = blk + tot
        nt = self._fs.get(nb)
        if nt is not None and tot + nt >= need_tot:
            self._fdel(nb, nt)
            ntot = tot + nt
            rem = ntot - need_tot
            if rem >= _MINBLK:
                self._fadd(blk + need_tot, rem)
                ntot = need_tot
            _PACK_U64(buf, blk, ntot)
            if self._live is not None:
                self._live[p] = n
            return p
        if nb == self._brk:
            new_brk = blk + need_tot
            if self._reserve(new_brk):
                buf = self._get_buf()
                _PACK_U64(buf, blk, need_tot)
                self._brk = new_brk
                if self._live is not None:
                    self._live[p] = n
                return p
        q = self.malloc(n)
        if not q:
            return 0
        buf = self._get_buf()
        copy_n = tot - _HDR
        if copy_n > n:
            copy_n = n
        if copy_n > 0:
            buf[q : q + copy_n] = buf[p : p + copy_n]
        self.free(p)
        return q
