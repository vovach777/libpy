"""ABI vocabulary of LibPy: intrinsic / cfunc decorators and the inline-template table.

LibPy owns the process memory (`FlatMemory`) and its typed views. Generated code never
names the views: it uses intrinsics (`ld_i32`, `st_f64`, ...) that LibPy declares as plain
Python functions with decorators:

    @pure
    @intrinsic("ld.i32", mode="inline")
    def ld_i32(a):
        return M.i32[a >> 2]

* At run time the decorators only record metadata (`fn.__intrinsic__`, `fn.__cfunc__`).
* Tools read them statically (via AST). A function declared `mode="inline"` whose body is
  a single `return EXPR` or a single statement, with every parameter used exactly once,
  becomes an inline template: `abi_text()` publishes `ld_i32  e  M.i32[($0) >> 2]`.
* A materializer substitutes `$0`, `$1`, ... with the (parenthesized) call arguments and
  never needs to know how the memory is laid out. The table carries `#pyabi <hash>` (hash
  of the intrinsic sources, see `memops.abi_hash()`), so a program materialized against
  one LibPy refuses to run on another.
"""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

__all__ = [
    "intrinsic",
    "pure",
    "const",
    "cfunc",
    "inline_templates",
    "abi_text",
    "parse_abi_text",
    "source_hash",
]


def intrinsic(op: str, *, mode: str = "inline", pure: bool = False,
              const: bool = False) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Declare a function as a compiler intrinsic.

    op:   canonical intrinsic key (e.g. 'ld.i32', 'st.f64', 'int.tdiv').
    mode: 'inline' -> the body may be substituted at the call site;
          'call'   -> always called.
    pure / const: like GCC __attribute__((pure)) / ((const)).
    """
    if mode not in ("inline", "call"):
        raise ValueError(f"Unsupported intrinsic mode {mode!r} for {op!r}")

    def _wrap(fn: Callable[..., Any]) -> Callable[..., Any]:
        meta = getattr(fn, "__intrinsic__", {})
        meta.update({"op": op, "mode": mode, "pure": bool(pure or const), "const": bool(const)})
        fn.__intrinsic__ = meta
        return fn

    return _wrap


def pure(fn: Callable[..., Any]) -> Callable[..., Any]:
    """GCC-style __attribute__((pure)) marker."""
    meta = getattr(fn, "__intrinsic__", {})
    meta["pure"] = True
    fn.__intrinsic__ = meta
    return fn


def const(fn: Callable[..., Any]) -> Callable[..., Any]:
    """GCC-style __attribute__((const)) marker (implies pure)."""
    meta = getattr(fn, "__intrinsic__", {})
    meta["pure"] = True
    meta["const"] = True
    fn.__intrinsic__ = meta
    return fn


def cfunc(fn: Optional[Callable[..., Any]] = None, *, mode: str = "call",
          pure: bool = False, const: bool = False) -> Any:
    """Mark a Python function as a C-callable library function (C ABI export).

    The Python function name IS the C symbol, so one module source works both as a shared
    object and when statically linked into one namespace with the program. Tools (py2o.py)
    export exactly the decorated functions.
    """
    if mode not in ("inline", "call"):
        raise ValueError(f"Unsupported cfunc mode {mode!r}")

    def _wrap(f: Callable[..., Any]) -> Callable[..., Any]:
        f.__cfunc__ = {"name": f.__name__, "mode": mode,
                       "pure": bool(pure or const), "const": bool(const)}
        return f

    return _wrap(fn) if fn is not None else _wrap


# ---------- Static (AST) extraction of inline templates ----------

def _decorator_name(dec: ast.expr) -> Optional[str]:
    target = dec.func if isinstance(dec, ast.Call) else dec
    if isinstance(target, ast.Attribute):
        return target.attr
    if isinstance(target, ast.Name):
        return target.id
    return None


def _inline_meta(node: ast.FunctionDef) -> Optional[Tuple[str, str]]:
    """Return (op, mode) of an @intrinsic function, else None."""
    for dec in node.decorator_list:
        if _decorator_name(dec) == "intrinsic" and isinstance(dec, ast.Call) and dec.args:
            op = ast.literal_eval(dec.args[0])
            mode = "inline"
            for kw in dec.keywords:
                if kw.arg == "mode":
                    mode = ast.literal_eval(kw.value)
            return str(op), str(mode)
    return None


def _template(node: ast.FunctionDef) -> Optional[Tuple[str, str]]:
    """(kind, template) for an inlinable body; kind 'e' = expression, 's' = statement.

    Returns None when the body cannot be substituted textually without changing semantics
    (more than one statement, or a parameter used zero or several times)."""
    body = node.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    if len(body) != 1:
        return None
    stmt = body[0]
    if isinstance(stmt, ast.Return) and stmt.value is not None:
        kind, root = "e", stmt.value
    elif isinstance(stmt, (ast.Assign, ast.Expr)):
        kind, root = "s", stmt
    else:
        return None
    params = [a.arg for a in node.args.args]
    if node.args.vararg or node.args.kwarg or node.args.kwonlyargs or node.args.posonlyargs:
        return None
    uses = {p: 0 for p in params}
    for n in ast.walk(root):
        if isinstance(n, ast.Name) and n.id in uses:
            uses[n.id] += 1
    if any(c != 1 for c in uses.values()):
        return None
    sent = {p: f"__LIBPY_ABI_ARG_{i}__" for i, p in enumerate(params)}

    class _Sub(ast.NodeTransformer):
        def visit_Name(self, n: ast.Name) -> ast.AST:
            if n.id in sent:
                return ast.copy_location(ast.Name(id=sent[n.id], ctx=n.ctx), n)
            return n

    clone = ast.parse(ast.unparse(root), mode="eval" if kind == "e" else "exec")
    target = clone.body if kind == "e" else clone.body[0]
    text = ast.unparse(_Sub().visit(target))
    if "$" in text or "\t" in text or "\n" in text:
        return None
    # `$i` is replaced by the materializer with "(<argument i>)" (digits read greedily).
    for i, p in enumerate(params):
        text = text.replace(sent[p], f"${i}")
    return kind, text


def inline_templates(src: str) -> Dict[str, Tuple[str, int, str]]:
    """{function name: (kind, nparams, template)} for every inlinable @intrinsic in `src`."""
    out: Dict[str, Tuple[str, int, str]] = {}
    tree = ast.parse(src)
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        meta = _inline_meta(node)
        if meta is None or meta[1] != "inline":
            continue
        t = _template(node)
        if t is not None:
            out[node.name] = (t[0], len(node.args.args), t[1])
    # Module-level aliases `name = other_intrinsic` share the template.
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 \
                and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Name) \
                and node.value.id in out:
            out[node.targets[0].id] = out[node.value.id]
    return out


def abi_text(paths: Optional[List[str]] = None) -> str:
    """Inline-template table published by LibPy (one line per intrinsic):

        <name> TAB <e|s> TAB <nparams> TAB <template with $0..$N-1>

    preceded by `#pyabi <hash>`. Default source: libpy/memops.py."""
    if paths is None:
        paths = [str(Path(__file__).with_name("memops.py"))]
    rows: List[str] = []
    srcs: List[bytes] = []
    for p in paths:
        raw = Path(p).read_bytes()
        srcs.append(raw)
        for name, (kind, n, tmpl) in sorted(inline_templates(raw.decode("utf-8")).items()):
            rows.append(f"{name}\t{kind}\t{n}\t{tmpl}")
    body = "\n".join(rows) + "\n"
    return f"#pyabi {source_hash(srcs)}\n" + body


def source_hash(sources: List[bytes]) -> str:
    """ABI identity: hash of the intrinsic source text(s). Cheap to recompute at load time
    (no AST), and any change to the owner's intrinsics changes it."""
    h = hashlib.sha256()
    for raw in sources:
        h.update(raw)
    return h.hexdigest()[:16]


def parse_abi_text(text: str) -> Tuple[str, Dict[str, Tuple[str, int, str]]]:
    """Inverse of abi_text(): (hash, {name: (kind, nparams, template)})."""
    h = ""
    table: Dict[str, Tuple[str, int, str]] = {}
    for line in text.splitlines():
        if line.startswith("#pyabi "):
            h = line.split()[1]
        elif line and not line.startswith("#"):
            name, kind, n, tmpl = line.split("\t", 3)
            table[name] = (kind, int(n), tmpl)
    return h, table
