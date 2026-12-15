#!/usr/bin/env python3
"""Generate LibPy emitters (stdio, libc, libm, alloc) in pcc/cc2/cc2.python.c.

Usage:
    python3 tools/gen_libpy.py <path/to/libpy> cc2/cc2.python.c
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

BEGIN = "/* BEGIN GENERATED CRT -- tools/gen_crt.py, не править руками */"
END = "/* END GENERATED CRT */"
CHUNK = 96


def c_lit(s: str) -> str:
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif " " <= ch <= "~":
            out.append(ch)
        else:
            raise SystemExit(f"gen_libpy: non-ASCII char {ch!r}")
    return '"' + "".join(out) + '"'


def emit_c_func(func_name: str, var_name: str, src: str, label: str) -> list[str]:
    compile(src, label, "exec")
    digest = hashlib.sha256(src.encode()).hexdigest()[:16]
    line = f"{var_name} = {ascii(src)}\n"
    pieces = [line[i : i + CHUNK] for i in range(0, len(line), CHUNK)]
    body = [
        f"/* {label} ({len(src)} B) sha256:{digest} */",
        f"static void {func_name}(void)",
        "{",
        "\tstatic const char *src[] = {",
    ]
    body += [f"\t\t{c_lit(p)}," for p in pieces]
    body += [
        "\t\t0",
        "\t};",
        "\tint i;",
        "\tfor (i = 0; src[i]; i++)",
        "\t\tfputs(src[i], stdout);",
        "}",
    ]
    return body


def main() -> int:
    if len(sys.argv) != 3:
        sys.stderr.write("usage: gen_libpy.py <path/to/libpy> <cc2.python.c>\n")
        return 2
    libpy_dir = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(libpy_dir.parent))
    from libpy.bundle import (
        extract_alloc,
        extract_libm_subset,
        extract_stdio_full,
        shake_module,
        load_module_source,
    )

    stdio_src = extract_stdio_full()
    libc_src = shake_module(load_module_source("libc"), keep_top={"Libc", "CLOCKS_PER_SEC", "TM_SIZE"})
    libm_src = shake_module(load_module_source("libm"), keep_top={"Libm", "EDOM", "ERANGE"})
    alloc_src = extract_alloc()
    def _shrink_indent(src: str) -> str:
        out = []
        for ln in src.splitlines():
            st = ln.lstrip(" ")
            if not st:
                continue
            ind = (len(ln) - len(st)) // 4
            out.append(" " * ind + st)
        return "\n".join(out) + "\n"
    stdio_src = _shrink_indent(stdio_src)
    libc_src = _shrink_indent(libc_src)
    libm_src = _shrink_indent(libm_src)
    alloc_src = _shrink_indent(alloc_src)

    body = [BEGIN, "/* Auto-generated from LibPy by tools/gen_libpy.py */"]
    body += emit_c_func("emit_libpy_stdio", "_LIBPY_STDIO_SRC", stdio_src, "libpy/stdio.py")
    body += emit_c_func("emit_libpy_libc", "_LIBPY_LIBC_SRC", libc_src, "libpy/libc.py")
    body += emit_c_func("emit_libpy_libm", "_LIBPY_LIBM_SRC", libm_src, "libpy/libm.py")
    body += emit_c_func("emit_libpy_alloc", "_LIBPY_ALLOC_SRC", alloc_src, "libpy/alloc.py")
    body.append(END)

    path = Path(sys.argv[2])
    text = path.read_text(encoding="utf-8")
    block = "\n".join(body)
    assert BEGIN in text and END in text, "CRT markers not found in cc2.python.c"
    a = text.index(BEGIN)
    b = text.index(END) + len(END)
    path.write_text(text[:a] + block + text[b:], encoding="utf-8")
    print(
        f"gen_libpy: stdio={len(stdio_src)}B libc={len(libc_src)}B "
        f"libm={len(libm_src)}B alloc={len(alloc_src)}B -> {path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
