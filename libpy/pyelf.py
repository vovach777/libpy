"""PyELF — version-independent static archive (.pyelf) & executor for LibPy.

Provides a C-toolchain-style split between:
  - Source files (`libpy/*.py`): canonical, readable, directly importable.
  - Archive file (`libpy.pyelf` / `libpy.pyelfz`, format PYELF1): AST-analyzed
    symbol/granule table with exact dependency graph and normalized bodies,
    completely independent of CPython AST node schema changes across versions.
  - Static linker (`pyelf link`): transitive closure (gc-sections) from needed
    symbols into a flat `crt0` (no `exec()`, no `ModuleType`), or into a
    self-contained executable `.pyelf` (`kind="exec"`).
  - Executor / dynamic loader (`pyelf exec`):
      * executes a `kind="exec"` `.pyelf` directly in memory;
      * or mounts a `kind="archive"` `libpy.pyelf` as virtual `libpy.*` modules
        in `sys.modules` and runs any Python script without `libpy/` on disk.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import sys
import types
import zlib
from pathlib import Path
from typing import Any

MAGIC = "PYELF1"
ZLIB_HEADER = b"PYELF1Z\n"
ABI_VERSION = 1
DEFAULT_MODULES = ("alloc", "stdio", "libc", "libm", "process")


def _drop_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        return body[1:]
    return body


def _strip_fn_docstring(fn: ast.FunctionDef) -> ast.FunctionDef:
    fn = ast.fix_missing_locations(fn)
    fn.body = _drop_docstring(fn.body) or [ast.Pass()]
    return fn


def _names_in_node(node: ast.AST) -> set[str]:
    out: set[str] = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            out.add(sub.id)
    return out


def _self_attrs_in_node(node: ast.AST) -> set[str]:
    out: set[str] = set()
    for sub in ast.walk(node):
        if (
            isinstance(sub, ast.Attribute)
            and isinstance(sub.value, ast.Name)
            and sub.value.id == "self"
        ):
            out.add(sub.attr)
    return out


def _assign_targets(stmt: ast.Assign) -> list[str]:
    names: list[str] = []
    for t in stmt.targets:
        if isinstance(t, ast.Name):
            names.append(t.id)
        elif isinstance(t, (ast.Tuple, ast.List)):
            for elt in t.elts:
                if isinstance(elt, ast.Name):
                    names.append(elt.id)
    return names


def _analyze_module(mod_name: str, source: str) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Decompose a LibPy module into atomic granules with dependency metadata."""
    tree = ast.parse(source)
    body = _drop_docstring(tree.body)

    # 1. Collect imports: stdlib imports vs relative intra-libpy imports
    stdlib_imports: dict[str, str] = {}   # local_name -> canonical import stmt
    rel_imports: dict[str, str] = {}      # local_name -> "other_mod:symbol"
    top_stmts: list[ast.stmt] = []

    for stmt in body:
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "__future__":
            continue
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                local = alias.asname or alias.name.split(".")[0]
                code = f"import {alias.name} as {alias.asname}" if alias.asname else f"import {alias.name}"
                stdlib_imports[local] = code
        elif isinstance(stmt, ast.ImportFrom):
            if stmt.level and stmt.module:
                for alias in stmt.names:
                    local = alias.asname or alias.name
                    rel_imports[local] = f"{stmt.module}:{alias.name}"
            else:
                mod = stmt.module or ""
                for alias in stmt.names:
                    local = alias.asname or alias.name
                    if alias.asname:
                        code = f"from {mod} import {alias.name} as {alias.asname}"
                    else:
                        code = f"from {mod} import {alias.name}"
                    stdlib_imports[local] = code
        else:
            top_stmts.append(stmt)

    # 2. Index top-level symbol definitions -> granule id
    local_sym_to_id: dict[str, str] = {}
    for stmt in top_stmts:
        if isinstance(stmt, (ast.FunctionDef, ast.ClassDef)):
            local_sym_to_id[stmt.name] = f"{mod_name}:{stmt.name}"
        elif isinstance(stmt, ast.Assign):
            names = _assign_targets(stmt)
            if names:
                gid = f"{mod_name}:{names[0]}"
                for n in names:
                    local_sym_to_id[n] = gid
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            local_sym_to_id[stmt.target.id] = f"{mod_name}:{stmt.target.id}"

    def resolve_refs(used_names: set[str], exclude: set[str]) -> tuple[list[str], list[str]]:
        deps: set[str] = set()
        imps: set[str] = set()
        for n in used_names:
            if n in exclude:
                continue
            if n in local_sym_to_id:
                deps.add(local_sym_to_id[n])
            elif n in rel_imports:
                deps.add(rel_imports[n])
            elif n in stdlib_imports:
                imps.add(stdlib_imports[n])
        return sorted(deps), sorted(imps)

    # 3. Emit granules
    sections: list[dict[str, Any]] = []
    exports: dict[str, str] = {}

    for stmt in top_stmts:
        if isinstance(stmt, ast.Assign):
            names = _assign_targets(stmt)
            if not names:
                continue
            gid = f"{mod_name}:{names[0]}"
            deps, imps = resolve_refs(_names_in_node(stmt.value), set(names))
            sections.append({
                "id": gid,
                "module": mod_name,
                "class": None,
                "name": names[0],
                "provides": names,
                "kind": "const",
                "deps": deps,
                "imports": imps,
                "body": ast.unparse(stmt),
            })
            for n in names:
                if not n.startswith("_"):
                    exports[n] = gid

        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            name = stmt.target.id
            gid = f"{mod_name}:{name}"
            used = _names_in_node(stmt.value) if stmt.value is not None else set()
            deps, imps = resolve_refs(used, {name})
            sections.append({
                "id": gid,
                "module": mod_name,
                "class": None,
                "name": name,
                "provides": [name],
                "kind": "const",
                "deps": deps,
                "imports": imps,
                "body": ast.unparse(stmt),
            })
            if not name.startswith("_"):
                exports[name] = gid

        elif isinstance(stmt, ast.FunctionDef):
            name = stmt.name
            gid = f"{mod_name}:{name}"
            _strip_fn_docstring(stmt)
            deps, imps = resolve_refs(_names_in_node(stmt), {name})
            sections.append({
                "id": gid,
                "module": mod_name,
                "class": None,
                "name": name,
                "provides": [name],
                "kind": "func",
                "deps": deps,
                "imports": imps,
                "body": ast.unparse(stmt),
            })
            if not name.startswith("_"):
                exports[name] = gid

        elif isinstance(stmt, ast.ClassDef):
            cls_name = stmt.name
            cls_id = f"{mod_name}:{cls_name}"
            if not cls_name.startswith("_"):
                exports[cls_name] = cls_id

            cls_body = _drop_docstring(stmt.body)
            meth_names: set[str] = set()
            alias_map: dict[str, str] = {}
            hdr_stmts: list[ast.stmt] = []

            for item in cls_body:
                if isinstance(item, ast.FunctionDef):
                    meth_names.add(item.name)
                elif (
                    isinstance(item, ast.Assign)
                    and len(item.targets) == 1
                    and isinstance(item.targets[0], ast.Name)
                    and isinstance(item.value, ast.Name)
                    and item.targets[0].id != "__slots__"
                ):
                    alias_map[item.targets[0].id] = item.value.id
                else:
                    hdr_stmts.append(item)

            # Class header granule (bases + __slots__ + non-alias class constants)
            hdr_names: set[str] = set()
            for b in stmt.bases:
                hdr_names |= _names_in_node(b)
            for hs in hdr_stmts:
                hdr_names |= _names_in_node(hs)
            hdr_deps, hdr_imps = resolve_refs(hdr_names, {cls_name})
            if "__init__" in meth_names:
                init_id = f"{mod_name}:{cls_name}.__init__"
                if init_id not in hdr_deps:
                    hdr_deps = sorted(set(hdr_deps) | {init_id})

            bases_src = ", ".join(ast.unparse(b) for b in stmt.bases)
            cls_header_line = f"class {cls_name}({bases_src}):" if bases_src else f"class {cls_name}:"
            hdr_body_lines = [cls_header_line]
            for hs in hdr_stmts:
                for ln in ast.unparse(hs).splitlines():
                    hdr_body_lines.append("    " + ln)

            sections.append({
                "id": cls_id,
                "module": mod_name,
                "class": cls_name,
                "name": cls_name,
                "provides": [cls_name],
                "kind": "class_hdr",
                "deps": hdr_deps,
                "imports": hdr_imps,
                "body": "\n".join(hdr_body_lines),
            })

            # Class methods & aliases
            for item in cls_body:
                if isinstance(item, ast.FunctionDef):
                    mname = item.name
                    mid = f"{mod_name}:{cls_name}.{mname}"
                    _strip_fn_docstring(item)
                    deps, imps = resolve_refs(_names_in_node(item), {mname, cls_name})
                    dep_set = set(deps) | {cls_id}
                    for attr in _self_attrs_in_node(item):
                        if attr != mname and (attr in meth_names or attr in alias_map):
                            dep_set.add(f"{mod_name}:{cls_name}.{attr}")
                    sections.append({
                        "id": mid,
                        "module": mod_name,
                        "class": cls_name,
                        "name": mname,
                        "provides": [f"{cls_name}.{mname}"],
                        "kind": "method",
                        "deps": sorted(dep_set),
                        "imports": imps,
                        "body": ast.unparse(item),
                    })
                elif (
                    isinstance(item, ast.Assign)
                    and len(item.targets) == 1
                    and isinstance(item.targets[0], ast.Name)
                    and item.targets[0].id in alias_map
                ):
                    aname = item.targets[0].id
                    target = alias_map[aname]
                    aid = f"{mod_name}:{cls_name}.{aname}"
                    dep_set = {cls_id}
                    if target in meth_names or target in alias_map:
                        dep_set.add(f"{mod_name}:{cls_name}.{target}")
                    sections.append({
                        "id": aid,
                        "module": mod_name,
                        "class": cls_name,
                        "name": aname,
                        "provides": [f"{cls_name}.{aname}"],
                        "kind": "alias",
                        "deps": sorted(dep_set),
                        "imports": [],
                        "body": f"{aname} = {target}",
                    })

    return sections, exports


def pack_libpy(libpy_dir: Path | None = None, modules: tuple[str, ...] = DEFAULT_MODULES) -> dict[str, Any]:
    """Pack LibPy source modules into a PYELF1 archive dictionary."""
    base = libpy_dir or Path(__file__).resolve().parent
    all_sections: list[dict[str, Any]] = []
    all_exports: dict[str, str] = {}
    h = hashlib.sha256()

    for mod in modules:
        src_path = base / f"{mod}.py"
        text = src_path.read_text(encoding="utf-8")
        h.update(mod.encode("utf-8"))
        h.update(b"\0")
        h.update(text.encode("utf-8"))
        secs, exps = _analyze_module(mod, text)
        all_sections.extend(secs)
        all_exports.update(exps)

    return {
        "magic": MAGIC,
        "abi": ABI_VERSION,
        "kind": "archive",
        "min_python": "3.8",
        "sha256": h.hexdigest()[:16],
        "modules": list(modules),
        "exports": all_exports,
        "sections": all_sections,
        "entry": None,
    }


def save_pyelf(obj: dict[str, Any], path: Path, *, compress: bool = False) -> int:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if compress:
        data = ZLIB_HEADER + zlib.compress(raw, 9)
    else:
        data = raw
    path.write_bytes(data)
    return len(data)


def load_pyelf(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if data.startswith(ZLIB_HEADER):
        raw = zlib.decompress(data[len(ZLIB_HEADER):])
    else:
        raw = data
    obj = json.loads(raw.decode("utf-8"))
    if obj.get("magic") != MAGIC or obj.get("abi") != ABI_VERSION:
        raise ValueError(f"Unsupported PyELF file: magic={obj.get('magic')} abi={obj.get('abi')}")
    return obj


def _resolve_closure(archive: dict[str, Any], roots: list[str]) -> list[dict[str, Any]]:
    """GC-sections: transitive closure over granule dependencies in deterministic order."""
    by_id: dict[str, dict[str, Any]] = {s["id"]: s for s in archive["sections"]}
    exports: dict[str, str] = archive.get("exports", {})

    needed: set[str] = set()
    queue: list[str] = []
    for r in roots:
        gid = r if r in by_id else exports.get(r)
        if gid is None:
            raise KeyError(f"Unknown PyELF symbol: {r}")
        if gid not in needed:
            needed.add(gid)
            queue.append(gid)

    while queue:
        cur = queue.pop()
        sec = by_id.get(cur)
        if sec is None:
            continue
        for dep in sec.get("deps", ()):
            if dep in by_id and dep not in needed:
                needed.add(dep)
                queue.append(dep)

    return [s for s in archive["sections"] if s["id"] in needed]


def _assemble_sections(sections: list[dict[str, Any]]) -> str:
    """Render selected granules into flat Python code (no exec, no ModuleType)."""
    imports: list[str] = []
    seen_imp: set[str] = set()
    for s in sections:
        for imp in s.get("imports", ()):
            if imp not in seen_imp:
                seen_imp.add(imp)
                imports.append(imp)

    # Group class methods/aliases under their class header
    class_members: dict[tuple[str, str], list[dict[str, Any]]] = {}
    top_items: list[dict[str, Any]] = []
    for s in sections:
        if s["kind"] in ("method", "alias"):
            class_members.setdefault((s["module"], s["class"]), []).append(s)
        else:
            top_items.append(s)

    chunks: list[str] = []
    if imports:
        chunks.append("\n".join(imports))

    for s in top_items:
        if s["kind"] == "class_hdr":
            lines = [s["body"]]
            members = class_members.get((s["module"], s["class"]), [])
            if not members and len(s["body"].splitlines()) == 1:
                lines.append("    pass")
            else:
                for m in members:
                    for ln in m["body"].splitlines():
                        lines.append("    " + ln)
            chunks.append("\n".join(lines))
        else:
            chunks.append(s["body"])

    return "\n\n".join(chunks) + "\n"


def link_crt0(
    archive: dict[str, Any],
    roots: list[str],
    *,
    app_code: str | None = None,
    compact_fn: Any = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Statically link selected PyELF granules into flat crt0 (+ optional app code)."""
    selected = _resolve_closure(archive, roots)
    crt0 = _assemble_sections(selected)
    if app_code is not None:
        full = crt0 + "\n" + app_code
    else:
        full = crt0
    if compact_fn is not None:
        full = compact_fn(full, is_runtime=False)
    return full, selected


def pack_executable(
    archive: dict[str, Any],
    roots: list[str],
    app_code: str,
    *,
    entry_name: str = "__main__",
) -> dict[str, Any]:
    """Create a self-contained PYELF1 executable (`kind="exec"`)."""
    selected = _resolve_closure(archive, roots)
    h = hashlib.sha256(app_code.encode("utf-8")).hexdigest()[:16]
    return {
        "magic": MAGIC,
        "abi": ABI_VERSION,
        "kind": "exec",
        "min_python": archive.get("min_python", "3.8"),
        "sha256": h,
        "modules": sorted({s["module"] for s in selected}),
        "exports": {},
        "sections": selected,
        "entry": {"name": entry_name, "code": app_code},
    }


def load_pyelf_package(archive_path: Path) -> types.ModuleType:
    """Dynamic ELF loader: mount a PYELF1 archive as `libpy.*` in sys.modules."""
    archive = load_pyelf(archive_path)
    if archive.get("kind") != "archive":
        raise ValueError("Expected kind='archive' PyELF file for dynamic loading")

    pkg = types.ModuleType("libpy")
    pkg.__path__ = []  # mark as package
    pkg.__file__ = f"<pyelf:{archive_path.name}>"
    sys.modules["libpy"] = pkg

    # Group sections per module in archive order
    by_mod: dict[str, list[dict[str, Any]]] = {m: [] for m in archive["modules"]}
    for s in archive["sections"]:
        by_mod.setdefault(s["module"], []).append(s)

    # Execute each submodule in dependency order and bind intra-package symbols
    loaded_mods: dict[str, types.ModuleType] = {}
    for mod_name in archive["modules"]:
        full_name = f"libpy.{mod_name}"
        m = types.ModuleType(full_name)
        m.__package__ = "libpy"
        m.__file__ = f"<pyelf:{archive_path.name}:{mod_name}>"
        # Inject cross-module symbols from already-loaded libpy modules
        for prev_name, prev_mod in loaded_mods.items():
            for s in by_mod.get(prev_name, ()):
                if s["kind"] in ("const", "func", "class_hdr"):
                    for pname in s.get("provides", ()):
                        if hasattr(prev_mod, pname):
                            m.__dict__.setdefault(pname, getattr(prev_mod, pname))
        src = _assemble_sections(by_mod.get(mod_name, []))
        exec(compile(src, m.__file__, "exec"), m.__dict__)
        sys.modules[full_name] = m
        setattr(pkg, mod_name, m)
        loaded_mods[mod_name] = m

    # Populate top-level `libpy` exports
    for exp_name, gid in archive.get("exports", {}).items():
        mod_name = gid.split(":", 1)[0]
        if mod_name in loaded_mods and hasattr(loaded_mods[mod_name], exp_name):
            setattr(pkg, exp_name, getattr(loaded_mods[mod_name], exp_name))

    return pkg


def exec_pyelf(path: Path, argv: list[str]) -> int:
    """Execute a `kind="exec"` PyELF binary directly in memory."""
    obj = load_pyelf(path)
    if obj.get("kind") != "exec" or not obj.get("entry"):
        raise ValueError(f"{path} is not a PyELF executable (kind={obj.get('kind')})")
    crt0 = _assemble_sections(obj["sections"])
    full_src = crt0 + "\n" + obj["entry"]["code"]
    ns: dict[str, Any] = {"__name__": "__main__", "__file__": f"<pyelf:{path.name}>"}
    old_argv = sys.argv
    sys.argv = [str(path)] + argv
    try:
        try:
            exec(compile(full_src, ns["__file__"], "exec"), ns)
            return 0
        except SystemExit as e:
            return int(e.code) if isinstance(e.code, int) else (0 if e.code is None else 1)
    finally:
        sys.argv = old_argv


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(
            "usage: pyelf <command> ...\n"
            "  pack  [-o libpy.pyelf] [-z] [--src-dir DIR]\n"
            "  info  <file.pyelf>\n"
            "  link  <libpy.pyelf> --need sym1,sym2 [--app app.py] [-o out.py|--exec-out app.pyelf] [-z]\n"
            "  exec  <app.pyelf> [-- args...] | exec --lib <libpy.pyelf> <script.py> [-- args...]"
        )
        return 0

    cmd, rest = args[0], args[1:]

    if cmd == "pack":
        out = Path("libpy.pyelf")
        compress = False
        src_dir: Path | None = None
        i = 0
        while i < len(rest):
            if rest[i] == "-o":
                out = Path(rest[i + 1]); i += 2
            elif rest[i] == "-z":
                compress = True; i += 1
            elif rest[i] == "--src-dir":
                src_dir = Path(rest[i + 1]); i += 2
            else:
                raise SystemExit(f"unknown arg: {rest[i]}")
        arch = pack_libpy(src_dir)
        nbytes = save_pyelf(arch, out, compress=compress)
        print(f"packed {len(arch['sections'])} granules ({len(arch['exports'])} exports) -> {out} ({nbytes} B, sha256={arch['sha256']})")
        return 0

    if cmd == "info":
        obj = load_pyelf(Path(rest[0]))
        print(f"PYELF1 abi={obj['abi']} kind={obj['kind']} sha256={obj['sha256']} min_py={obj['min_python']}")
        print(f"modules: {', '.join(obj['modules'])}")
        print(f"sections: {len(obj['sections'])}  exports: {len(obj.get('exports', {}))}")
        by_mod: dict[str, int] = {}
        for s in obj["sections"]:
            by_mod[s["module"]] = by_mod.get(s["module"], 0) + 1
        for m, cnt in by_mod.items():
            print(f"  {m:10s} {cnt:3d} granules")
        return 0

    if cmd == "link":
        arch_path = Path(rest[0])
        roots: list[str] = []
        app_path: Path | None = None
        out_py: Path | None = None
        out_exec: Path | None = None
        compress = False
        i = 1
        while i < len(rest):
            if rest[i] == "--need":
                roots.extend(x for x in rest[i + 1].split(",") if x); i += 2
            elif rest[i] == "--app":
                app_path = Path(rest[i + 1]); i += 2
            elif rest[i] == "-o":
                out_py = Path(rest[i + 1]); i += 2
            elif rest[i] == "--exec-out":
                out_exec = Path(rest[i + 1]); i += 2
            elif rest[i] == "-z":
                compress = True; i += 1
            else:
                raise SystemExit(f"unknown arg: {rest[i]}")
        arch = load_pyelf(arch_path)
        app_code = app_path.read_text(encoding="utf-8") if app_path else None
        if out_exec is not None:
            if app_code is None:
                raise SystemExit("--exec-out requires --app")
            exe = pack_executable(arch, roots, app_code)
            nbytes = save_pyelf(exe, out_exec, compress=compress)
            print(f"linked {len(exe['sections'])}/{len(arch['sections'])} granules -> {out_exec} ({nbytes} B)")
        else:
            code, sel = link_crt0(arch, roots, app_code=app_code)
            if out_py:
                out_py.write_text(code, encoding="utf-8")
                print(f"linked {len(sel)}/{len(arch['sections'])} granules -> {out_py} ({len(code)} B)")
            else:
                sys.stdout.write(code)
        return 0

    if cmd == "exec":
        if rest and rest[0] == "--lib":
            lib_path = Path(rest[1])
            script = Path(rest[2])
            s_args = rest[3:]
            if s_args and s_args[0] == "--":
                s_args = s_args[1:]
            load_pyelf_package(lib_path)
            ns: dict[str, Any] = {"__name__": "__main__", "__file__": str(script)}
            old_argv = sys.argv
            sys.argv = [str(script)] + s_args
            try:
                try:
                    exec(compile(script.read_text(encoding="utf-8"), str(script), "exec"), ns)
                    return 0
                except SystemExit as e:
                    return int(e.code) if isinstance(e.code, int) else (0 if e.code is None else 1)
            finally:
                sys.argv = old_argv
        else:
            exe_path = Path(rest[0])
            s_args = rest[1:]
            if s_args and s_args[0] == "--":
                s_args = s_args[1:]
            return exec_pyelf(exe_path, s_args)

    raise SystemExit(f"unknown command: {cmd}")


if __name__ == "__main__":
    raise SystemExit(main())
