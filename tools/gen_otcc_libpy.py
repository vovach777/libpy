#!/usr/bin/env python3
"""Generate C emission code for otcc_py.c from LibPy (single source of truth).

Usage:
    python3 tools/gen_otcc_libpy.py <path/to/libpy> <path/to/otcc_py.c>

Generates:
1. emit_crt_stdio_fmt() from libpy/stdio.py (printf formatter core)
2. emit_libpy_libm()    from libpy/libm.py  (glibc x86-64 math wrappers)

Rewrites Python builtins/stdlib references to otcc_py's underscore-prefixed
runtime aliases so user C variables can never shadow them.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

BEGIN_MARKER = "/* === BEGIN GENERATED CRT/STDIO === */"
END_MARKER = "/* === END GENERATED CRT/STDIO === */"

STDIO_KEEP = {
    "_FMT_CACHE_MAX",
    "_FMT_CACHE",
    "_S_F64_PACK",
    "_S_U64_UNPACK",
    "_default_on_error",
    "_hex_round_up",
    "_hex_float",
    "_pad_raw",
    "_pad_num_parts",
    "parse_fmt",
    "format_parsed",
    "format_c",
}

STDIO_RENAME = {
    "_FMT_CACHE_MAX": "_CRT_FMT_CACHE_MAX",
    "_FMT_CACHE": "_CRT_FMT_CACHE",
    "_S_F64_PACK": "_CRT_S_F64_PACK",
    "_S_U64_UNPACK": "_CRT_S_U64_UNPACK",
    "_default_on_error": "_crt_on_error",
    "_hex_round_up": "_crt_hex_round_up",
    "_hex_float": "_crt_hex_float",
    "_pad_raw": "_crt_pad_raw",
    "_pad_num_parts": "_crt_pad_num_parts",
    "parse_fmt": "_crt_parse_fmt",
    "format_parsed": "_crt_format_parsed",
    "format_c": "_crt_format_c",
}

LIBM_FUNCS = [
    "sin", "cos", "tan", "asin", "acos", "atan", "atan2",
    "sinh", "cosh", "tanh", "exp", "exp2", "expm1",
    "log", "log10", "log2", "log1p", "pow", "sqrt", "cbrt",
    "hypot", "fabs", "copysign", "floor", "ceil", "trunc", "round",
    "fmod", "remainder", "ldexp", "ldexpl", "fmin", "fmax",
    "isnan", "isinf", "isfinite", "signbit",
]

LIBM_KEEP = set(LIBM_FUNCS) | {
    "EDOM", "ERANGE", "_INF", "_NAN", "_copysign", "_isinf", "_isnan",
    "_is_odd_int", "_set_err",
}

LIBM_RENAME = {
    "EDOM": "_LM_EDOM",
    "ERANGE": "_LM_ERANGE",
    "_INF": "_LM_INF",
    "_NAN": "_LM_NAN",
    "_copysign": "_lm_copysign",
    "_isinf": "_lm_isinf",
    "_isnan": "_lm_isnan",
    "_is_odd_int": "_lm_is_odd_int",
    "_set_err": "_lm_set_err",
    **{fn: "_" + fn for fn in LIBM_FUNCS},
}

BUILTIN_ALIASES = {
    "len": "_len",
    "int": "_int",
    "float": "_float_t",
    "str": "_str_t",
    "bytes": "_bytes",
    "bytearray": "_bytearray",
    "isinstance": "_isinstance",
    "format": "_format",
    "chr": "_chr",
    "any": "_any",
    "tuple": "_tuple",
    "abs": "_abs",
    "getattr": "_getattr",
    "RuntimeError": "_RuntimeError",
    "ValueError": "_ValueError",
    "OverflowError": "_OverflowError",
    "math": "_math",
    "struct": "_struct",
}


def _drop_docstring(body):
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        return body[1:]
    return body


class _Rewriter(ast.NodeTransformer):
    def __init__(self, rename_top: dict[str, str]):
        self.rename_top = rename_top

    def visit_FunctionDef(self, node):
        if node.name in self.rename_top:
            node.name = self.rename_top[node.name]
        node.returns = None
        for a in node.args.args + node.args.kwonlyargs:
            a.annotation = None
        node.body = _drop_docstring(node.body)
        self.generic_visit(node)
        return node

    def visit_Name(self, node):
        if node.id in self.rename_top:
            node.id = self.rename_top[node.id]
        elif isinstance(node.ctx, ast.Load) and node.id in BUILTIN_ALIASES:
            node.id = BUILTIN_ALIASES[node.id]
        return node


def _extract(path: Path, keep: set[str], rename: dict[str, str]) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    kept = []
    for st in tree.body:
        if isinstance(st, ast.FunctionDef) and st.name in keep:
            kept.append(st)
        elif isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
            if st.targets[0].id in keep:
                kept.append(st)
    mod = ast.Module(body=kept, type_ignores=[])
    _Rewriter(rename).visit(mod)
    ast.fix_missing_locations(mod)
    return [ln for ln in ast.unparse(mod).splitlines() if ln.strip()]


def escape_c_printf_line(py_line: str) -> str:
    out = []
    for ch in py_line:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "%":
            out.append("%%")
        else:
            out.append(ch)
    return "".join(out)


def render_c_block(stdio_lines: list[str], libm_lines: list[str]) -> str:
    out = [
        BEGIN_MARKER,
        "/* Auto-generated from LibPy (stdio.py + libm.py) by tools/gen_otcc_libpy.py -- do not hand-edit. */",
        "void emit_crt_stdio_fmt() {",
    ]
    for ln in stdio_lines:
        out.append(f'    printf("{escape_c_printf_line(ln)}\\n");')
    out.append("}")
    out.append("")
    out.append("void emit_libpy_libm() {")
    out.append('    printf("_abs = abs\\n_getattr = getattr\\n");')
    for ln in libm_lines:
        out.append(f'    printf("{escape_c_printf_line(ln)}\\n");')
    out.append("}")
    out.append(END_MARKER)
    return "\n".join(out)


def main() -> int:
    if len(sys.argv) != 3:
        sys.stderr.write("usage: gen_otcc_libpy.py <path/to/libpy> <path/to/otcc_py.c>\n")
        return 2
    libpy_dir = Path(sys.argv[1]).resolve()
    otcc_path = Path(sys.argv[2])

    stdio_lines = _extract(libpy_dir / "stdio.py", STDIO_KEEP, STDIO_RENAME)
    stdio_lines.append("def _cstr_b(p):")
    stdio_lines.append("    return p if _isinstance(p, _bytes) else _cstr(p).encode('latin1')")
    stdio_lines.append("def _fmt_c(fmt, args):")
    stdio_lines.append("    return _crt_format_c(fmt, args, _cstr_b)")

    libm_lines = _extract(libpy_dir / "libm.py", LIBM_KEEP, LIBM_RENAME)

    c_block = render_c_block(stdio_lines, libm_lines)
    src = otcc_path.read_text(encoding="utf-8")
    assert BEGIN_MARKER in src and END_MARKER in src, "CRT markers not found in otcc_py.c"
    i0 = src.index(BEGIN_MARKER)
    i1 = src.index(END_MARKER) + len(END_MARKER)
    otcc_path.write_text(src[:i0] + c_block + src[i1:], encoding="utf-8")
    print(
        f"gen_otcc_libpy: stdio={len(stdio_lines)} lines, libm={len(libm_lines)} lines -> {otcc_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
