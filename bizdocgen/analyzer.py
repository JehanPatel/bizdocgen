"""Stage 1: Deterministic AST analysis and bottom-up dependency graph builder."""

from __future__ import annotations

import ast
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import networkx as nx

EXCLUDED_DIRS = {
    ".venv",
    "venv",
    "__pycache__",
    "tests",
    "test",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "node_modules",
    "build",
    "dist",
    ".next",
    "out",
    "coverage",
    "docs_output",
}

PYTHON_EXTENSIONS = {".py"}
TS_EXTENSIONS = {".ts", ".tsx"}
JS_EXTENSIONS = {".js", ".jsx", ".mjs", ".cjs"}
FRONTEND_EXTENSIONS = TS_EXTENSIONS | JS_EXTENSIONS
SUPPORTED_EXTENSIONS = PYTHON_EXTENSIONS | FRONTEND_EXTENSIONS

URL_PATTERN = re.compile(r"https?://[^\s'\"`<>]+", re.IGNORECASE)
API_ROUTE_PATTERN = re.compile(
    r"""['"`]((?:/api|/v\d+)/[A-Za-z0-9_.\-/:${}]*)['"`]""",
    re.IGNORECASE,
)
FILE_PATH_PATTERN = re.compile(
    r"(?:^|[\s'\"])([A-Za-z0-9_.\-/\\]+\.(?:csv|xlsx|xls|json|xml|txt|log|pdf|docx|html|sqlite|db|yaml|yml|ini|cfg|parquet))(?:\b|$)",
    re.IGNORECASE,
)

# JS/TS deterministic extraction patterns
JS_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
JS_LINE_COMMENT_RE = re.compile(r"(?<!:)//[^\n]*")
JS_IMPORT_FROM_RE = re.compile(
    r"""(?:import|export)\s+(?:type\s+)?(?:[\s\S]*?\s+from\s+)?['"]([^'"]+)['"]"""
)
JS_DYNAMIC_IMPORT_RE = re.compile(r"""\b(?:import|require)\s*\(\s*['"]([^'"]+)['"]\s*\)""")
JS_CONST_RE = re.compile(
    r"""^\s*(?:export\s+)?const\s+([A-Z][A-Z0-9_]*)\s*(?::[^=]+)?=\s*(['"`][^'"`\n]+['"`]|-?\d+(?:\.\d+)?|true|false)\s*;?""",
    re.MULTILINE,
)
JS_HTTP_CALL_RE = re.compile(
    r"""\b(?:fetch|axios(?:\.(?:get|post|put|patch|delete))?|api(?:\.(?:get|post|put|patch|delete))?)\s*\(\s*['"`]([^'"`\n]+)['"`]""",
    re.IGNORECASE,
)


@dataclass
class ModuleMetadata:
    """Deterministic facts extracted from a single Python or JS/TS file."""

    rel_path: str
    abs_path: Path
    sha256: str
    language: str = "python"
    local_imports: list[str] = field(default_factory=list)
    subprocess_scripts: list[str] = field(default_factory=list)
    constants: dict[str, str] = field(default_factory=dict)
    urls: list[str] = field(default_factory=list)
    api_endpoints: list[str] = field(default_factory=list)
    file_paths: list[str] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)


@dataclass
class ProjectAnalysis:
    """Complete deterministic analysis of a project."""

    project_root: Path
    entry_file: str | None
    modules: dict[str, ModuleMetadata]
    bottom_up_order: list[str]
    edges: list[tuple[str, str]]
    broken_cycles: list[tuple[str, str]] = field(default_factory=list)

    def language_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for meta in self.modules.values():
            counts[meta.language] = counts.get(meta.language, 0) + 1
        return dict(sorted(counts.items()))

    def format_hierarchy(self) -> str:
        """Render a concise, human-readable call/dependency hierarchy."""
        show_lang = len(self.language_counts()) > 1
        lines: list[str] = []
        if self.entry_file:
            lines.append(f"Entry point: {self.entry_file}")
        lines.append("Bottom-up execution/analysis order:")
        for idx, mod in enumerate(self.bottom_up_order, start=1):
            meta = self.modules[mod]
            tag = f"[{meta.language}] " if show_lang else ""
            if meta.dependencies:
                deps = ", ".join(meta.dependencies)
                lines.append(f"  {idx}. {tag}{mod} (uses: {deps})")
            else:
                lines.append(f"  {idx}. {tag}{mod} (leaf component)")
        if self.broken_cycles:
            lines.append("Circular dependencies broken deterministically:")
            for src, dst in self.broken_cycles:
                lines.append(f"  - {src} <-> {dst}")
        return "\n".join(lines)


def _normalize_rel(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    hasher.update(path.read_bytes())
    return hasher.hexdigest()


def _is_excluded(
    path: Path,
    root: Path,
    extra_excluded_dirs: Iterable[str] = (),
) -> bool:
    try:
        parts = path.resolve().relative_to(root.resolve()).parts
    except ValueError:
        return True
    excluded = EXCLUDED_DIRS | set(extra_excluded_dirs)
    return any(part in excluded or part.endswith(".egg-info") for part in parts[:-1])


def _detect_language(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in PYTHON_EXTENSIONS:
        return "python"
    if suffix in TS_EXTENSIONS:
        return "typescript"
    return "javascript"


def _is_supported_source_file(path: Path) -> bool:
    name = path.name.lower()
    if name.endswith(".d.ts") or name.endswith(".min.js") or name.endswith(".min.mjs"):
        return False
    return path.suffix.lower() in SUPPORTED_EXTENSIONS


def discover_source_files(
    project_root: Path,
    extra_excluded_dirs: Iterable[str] = (),
) -> list[Path]:
    """Discover Python and JS/TS/React source files under project_root."""
    files: list[Path] = []
    for candidate in sorted(project_root.rglob("*")):
        if not candidate.is_file():
            continue
        if not _is_supported_source_file(candidate):
            continue
        if not _is_excluded(candidate, project_root, extra_excluded_dirs):
            files.append(candidate.resolve())
    return files


def discover_python_files(
    project_root: Path,
    extra_excluded_dirs: Iterable[str] = (),
) -> list[Path]:
    """Discover all Python files under project_root excluding boilerplate dirs."""
    return [
        p for p in discover_source_files(project_root, extra_excluded_dirs)
        if p.suffix.lower() in PYTHON_EXTENSIONS
    ]


def _resolve_module_path(
    project_root: Path,
    current_file: Path,
    module_name: str | None,
    level: int = 0,
    available_rel_paths: set[str] | None = None,
) -> Path | None:
    """Resolve an import statement to a local .py file inside project_root."""
    base_dir = current_file.parent
    if level > 0:
        for _ in range(level - 1):
            base_dir = base_dir.parent
        search_roots = [base_dir]
    else:
        search_roots = [project_root, current_file.parent]

    parts = module_name.split(".") if module_name else []

    for root in search_roots:
        target_base = root.joinpath(*parts) if parts else root
        candidates = [
            target_base.with_suffix(".py") if parts else None,
            target_base / "__init__.py",
        ]
        for candidate in candidates:
            if candidate is None:
                continue
            try:
                resolved = candidate.resolve()
                rel = _normalize_rel(resolved, project_root)
            except (ValueError, OSError):
                continue
            if resolved.is_file() and (
                available_rel_paths is None or rel in available_rel_paths
            ):
                return resolved
    return None


def _resolve_script_reference(
    project_root: Path,
    current_file: Path,
    raw_ref: str,
    available_rel_paths: set[str],
) -> str | None:
    """Resolve a subprocess/runpy script path string to a project-local .py file."""
    cleaned = raw_ref.strip().strip("'\"")
    if not cleaned:
        return None

    # Handle `python script.py` inside os.system strings
    py_matches = re.findall(r"([A-Za-z0-9_.\-/\\]+\.py)\b", cleaned)
    candidates_to_try = py_matches if py_matches else [cleaned]

    for item in candidates_to_try:
        candidate_path = Path(item)
        if candidate_path.is_absolute():
            try:
                rel = _normalize_rel(candidate_path, project_root)
                if rel in available_rel_paths:
                    return rel
            except ValueError:
                continue
        for base in (current_file.parent, project_root):
            resolved = (base / item).resolve()
            try:
                rel = _normalize_rel(resolved, project_root)
            except ValueError:
                continue
            if rel in available_rel_paths:
                return rel
        # Fallback: match by basename if unique
        name = Path(item).name
        basename_matches = [
            rel for rel in available_rel_paths if Path(rel).name == name
        ]
        if len(basename_matches) == 1:
            return basename_matches[0]

    return None


def _safe_unparse_value(node: ast.AST) -> str | None:
    """Convert simple constant/literal AST nodes into readable strings."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (str, int, float, bool)):
            return repr(node.value) if isinstance(node.value, str) else str(node.value)
        return None
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        if len(node.elts) <= 12 and all(isinstance(e, ast.Constant) for e in node.elts):
            try:
                return ast.unparse(node)
            except Exception:
                return None
    if isinstance(node, ast.Dict):
        if (
            len(node.keys) <= 12
            and all(isinstance(k, ast.Constant) for k in node.keys if k is not None)
            and all(isinstance(v, ast.Constant) for v in node.values)
        ):
            try:
                return ast.unparse(node)
            except Exception:
                return None
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        if isinstance(node.operand.value, (int, float)):
            return f"-{node.operand.value}"
    return None


def _extract_string_literals(
    node: ast.AST,
    string_symbols: dict[str, str] | None = None,
) -> list[str]:
    """Extract constant string values (and simple variable references) from an AST node."""
    strings: list[str] = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            strings.append(sub.value)
        elif string_symbols and isinstance(sub, ast.Name) and sub.id in string_symbols:
            strings.append(string_symbols[sub.id])
    return strings


def _get_call_name(node: ast.Call) -> str:
    """Return dotted call name such as 'subprocess.run' or 'os.system'."""
    parts: list[str] = []
    curr: ast.AST = node.func
    while isinstance(curr, ast.Attribute):
        parts.append(curr.attr)
        curr = curr.value
    if isinstance(curr, ast.Name):
        parts.append(curr.id)
    return ".".join(reversed(parts))


def _is_script_exec_call(call_name: str) -> bool:
    return call_name in {
        "subprocess.run",
        "subprocess.Popen",
        "subprocess.call",
        "subprocess.check_call",
        "subprocess.check_output",
        "os.system",
        "runpy.run_path",
        "runpy.run_module",
    } or call_name.endswith((".Popen", ".run_path", ".run_module"))


def _strip_js_comments(source: str) -> str:
    """Remove JS/TS block and line comments while preserving URLs."""
    no_block = JS_BLOCK_COMMENT_RE.sub("", source)
    return JS_LINE_COMMENT_RE.sub("", no_block)


def _resolve_js_import(
    project_root: Path,
    current_file: Path,
    specifier: str,
    available_rel_paths: set[str],
) -> str | None:
    """Resolve a relative or @/ aliased JS/TS import to a project-local file."""
    cleaned = specifier.strip()
    if not cleaned:
        return None

    bases: list[Path] = []
    if cleaned.startswith("."):
        bases.append((current_file.parent / cleaned).resolve())
    elif cleaned.startswith("@/"):
        sub = cleaned[2:]
        # Try common src roots relative to nearest frontend root or project root
        for parent in (current_file.parent, *current_file.parents):
            bases.append((parent / "src" / sub).resolve())
            if parent == project_root:
                break
        bases.append((project_root / sub).resolve())
    else:
        return None

    ext_order = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
    for base in bases:
        candidates: list[Path] = []
        if base.suffix.lower() in SUPPORTED_EXTENSIONS:
            candidates.append(base)
        else:
            for ext in ext_order:
                candidates.append(base.with_suffix(ext))
            for ext in ext_order:
                candidates.append(base / f"index{ext}")

        for candidate in candidates:
            try:
                rel = _normalize_rel(candidate, project_root)
            except (ValueError, OSError):
                continue
            if rel in available_rel_paths:
                return rel
    return None


def analyze_js_ts_file(
    file_path: Path,
    project_root: Path,
    available_rel_paths: set[str],
) -> ModuleMetadata:
    """Extract deterministic imports, constants, and API endpoints from JS/TS/React files."""
    rel_path = _normalize_rel(file_path, project_root)
    source = file_path.read_text(encoding="utf-8", errors="replace")
    sha256 = _sha256_file(file_path)
    meta = ModuleMetadata(
        rel_path=rel_path,
        abs_path=file_path.resolve(),
        sha256=sha256,
        language=_detect_language(file_path),
    )

    cleaned = _strip_js_comments(source)
    local_imports: set[str] = set()
    urls: set[str] = set()
    api_endpoints: set[str] = set()
    file_paths: set[str] = set()

    for match in JS_IMPORT_FROM_RE.findall(cleaned):
        resolved = _resolve_js_import(project_root, file_path, match, available_rel_paths)
        if resolved and resolved != rel_path:
            local_imports.add(resolved)

    for match in JS_DYNAMIC_IMPORT_RE.findall(cleaned):
        resolved = _resolve_js_import(project_root, file_path, match, available_rel_paths)
        if resolved and resolved != rel_path:
            local_imports.add(resolved)

    for const_name, const_val in JS_CONST_RE.findall(cleaned):
        meta.constants[const_name] = const_val.strip()

    for endpoint in JS_HTTP_CALL_RE.findall(cleaned):
        ep = endpoint.strip()
        if ep.startswith(("http://", "https://")):
            urls.add(ep)
        else:
            api_endpoints.add(ep)

    for route in API_ROUTE_PATTERN.findall(cleaned):
        api_endpoints.add(route)

    for url in URL_PATTERN.findall(cleaned):
        urls.add(url.rstrip(").,;"))

    for fp in FILE_PATH_PATTERN.findall(cleaned):
        file_paths.add(fp)

    meta.local_imports = sorted(local_imports)
    meta.dependencies = sorted(local_imports)
    meta.urls = sorted(urls)
    meta.api_endpoints = sorted(api_endpoints)
    meta.file_paths = sorted(file_paths)
    return meta


def analyze_single_file(
    file_path: Path,
    project_root: Path,
    available_rel_paths: set[str],
) -> ModuleMetadata:
    """Dispatch static analysis for Python or JS/TS/React files."""
    if file_path.suffix.lower() in FRONTEND_EXTENSIONS:
        return analyze_js_ts_file(file_path, project_root, available_rel_paths)
    return _analyze_python_file(file_path, project_root, available_rel_paths)


def _analyze_python_file(
    file_path: Path,
    project_root: Path,
    available_rel_paths: set[str],
) -> ModuleMetadata:
    """Parse a single Python file with AST and extract deterministic facts."""
    rel_path = _normalize_rel(file_path, project_root)
    source = file_path.read_text(encoding="utf-8", errors="replace")
    sha256 = _sha256_file(file_path)

    meta = ModuleMetadata(
        rel_path=rel_path,
        abs_path=file_path.resolve(),
        sha256=sha256,
        language="python",
    )

    try:
        tree = ast.parse(source, filename=str(file_path))
    except SyntaxError:
        return meta

    local_imports: set[str] = set()
    subprocess_scripts: set[str] = set()
    urls: set[str] = set()
    file_paths: set[str] = set()
    string_symbols: dict[str, str] = {}

    # 1. Top-level constants (UPPER_CASE or simple numeric/string/collection assignments)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            val_repr = _safe_unparse_value(node.value)
            if val_repr is None:
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and (
                    target.id.isupper() or re.match(r"^[A-Z][A-Z0-9_]*$", target.id)
                ):
                    meta.constants[target.id] = val_repr
                if isinstance(target, ast.Name) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    string_symbols[target.id] = node.value.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            if isinstance(node.target, ast.Name) and (
                node.target.id.isupper() or re.match(r"^[A-Z][A-Z0-9_]*$", node.target.id)
            ):
                val_repr = _safe_unparse_value(node.value)
                if val_repr is not None:
                    meta.constants[node.target.id] = val_repr
            if isinstance(node.target, ast.Name) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                string_symbols[node.target.id] = node.value.value

    # Track simple local `.py` path assignments such as `script_path = Path(...) / NOTIFIER_SCRIPT`
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            var_name = node.targets[0].id
            if var_name not in string_symbols:
                for sub_str in _extract_string_literals(node.value, string_symbols):
                    if sub_str.lower().endswith(".py"):
                        string_symbols[var_name] = sub_str
                        break

    # 2. Imports, subprocess/runpy calls, URLs, and file paths
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                resolved = _resolve_module_path(
                    project_root,
                    file_path,
                    alias.name,
                    level=0,
                    available_rel_paths=available_rel_paths,
                )
                if resolved is not None:
                    dep_rel = _normalize_rel(resolved, project_root)
                    if dep_rel != rel_path:
                        local_imports.add(dep_rel)

        elif isinstance(node, ast.ImportFrom):
            resolved_base = _resolve_module_path(
                project_root,
                file_path,
                node.module,
                level=node.level,
                available_rel_paths=available_rel_paths,
            )
            if resolved_base is not None:
                dep_rel = _normalize_rel(resolved_base, project_root)
                if dep_rel != rel_path:
                    local_imports.add(dep_rel)

            # Also handle `from pkg import submodule`
            for alias in node.names:
                if alias.name == "*":
                    continue
                sub_mod = f"{node.module}.{alias.name}" if node.module else alias.name
                resolved_sub = _resolve_module_path(
                    project_root,
                    file_path,
                    sub_mod,
                    level=node.level,
                    available_rel_paths=available_rel_paths,
                )
                if resolved_sub is not None:
                    dep_rel = _normalize_rel(resolved_sub, project_root)
                    if dep_rel != rel_path:
                        local_imports.add(dep_rel)

        elif isinstance(node, ast.Call):
            call_name = _get_call_name(node)
            if _is_script_exec_call(call_name) and node.args:
                if call_name.endswith("run_module"):
                    for s in _extract_string_literals(node.args[0], string_symbols):
                        resolved_mod = _resolve_module_path(
                            project_root,
                            file_path,
                            s,
                            level=0,
                            available_rel_paths=available_rel_paths,
                        )
                        if resolved_mod is not None:
                            dep_rel = _normalize_rel(resolved_mod, project_root)
                            if dep_rel != rel_path:
                                subprocess_scripts.add(dep_rel)
                else:
                    for s in _extract_string_literals(node.args[0], string_symbols):
                        resolved_script = _resolve_script_reference(
                            project_root,
                            file_path,
                            s,
                            available_rel_paths,
                        )
                        if resolved_script and resolved_script != rel_path:
                            subprocess_scripts.add(resolved_script)

        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            text = node.value
            for match in URL_PATTERN.findall(text):
                urls.add(match.rstrip(").,;"))
            for match in FILE_PATH_PATTERN.findall(text):
                file_paths.add(match)
            for match in API_ROUTE_PATTERN.findall(f'"{text}"'):
                meta.api_endpoints.append(match)

    meta.local_imports = sorted(local_imports)
    meta.subprocess_scripts = sorted(subprocess_scripts)
    meta.dependencies = sorted(local_imports | subprocess_scripts)
    meta.urls = sorted(urls)
    meta.api_endpoints = sorted(set(meta.api_endpoints))
    meta.file_paths = sorted(file_paths)
    return meta


def _filter_reachable(
    modules: dict[str, ModuleMetadata],
    entry_rel: str,
) -> dict[str, ModuleMetadata]:
    """Return only modules reachable from entry_rel (including entry_rel)."""
    visited: set[str] = set()
    stack = [entry_rel]
    while stack:
        curr = stack.pop()
        if curr in visited or curr not in modules:
            continue
        visited.add(curr)
        for dep in modules[curr].dependencies:
            if dep not in visited:
                stack.append(dep)
    return {k: v for k, v in modules.items() if k in visited}


def _break_cycles_deterministically(graph: nx.DiGraph) -> list[tuple[str, str]]:
    """Break any directed cycles deterministically so topological_sort succeeds."""
    broken: list[tuple[str, str]] = []
    while True:
        try:
            cycle = nx.find_cycle(graph, orientation="original")
        except nx.NetworkXNoCycle:
            break
        # cycle is a list of (u, v, direction); pick lexicographically largest (u, v)
        edges_in_cycle = sorted((u, v) for u, v, _ in cycle)
        u, v = edges_in_cycle[-1]
        graph.remove_edge(u, v)
        broken.append((u, v))
    return broken


def analyze_project(
    project_root: str | Path,
    entry_file: str | Path | None = None,
    extra_excluded_dirs: Iterable[str] = (),
) -> ProjectAnalysis:
    """Analyze a Python and/or JS/TS/React project and return modules sorted bottom-up."""
    root = Path(project_root).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Project directory not found: {root}")

    source_files = discover_source_files(root, extra_excluded_dirs=extra_excluded_dirs)
    if not source_files:
        raise ValueError(
            f"No supported source files (.py, .ts, .tsx, .js, .jsx, .mjs, .cjs) found in: {root}"
        )

    available_rel_paths = {_normalize_rel(p, root) for p in source_files}
    modules: dict[str, ModuleMetadata] = {}
    for src_file in source_files:
        meta = analyze_single_file(src_file, root, available_rel_paths)
        modules[meta.rel_path] = meta

    entry_rel: str | None = None
    if entry_file is not None:
        entry_path = Path(entry_file)
        if not entry_path.is_absolute():
            # Try relative to project root first, then cwd
            candidate_root = (root / entry_path).resolve()
            candidate_cwd = entry_path.resolve()
            entry_path = candidate_root if candidate_root.is_file() else candidate_cwd
        if not entry_path.is_file():
            raise FileNotFoundError(f"Entry file not found: {entry_file}")
        entry_rel = _normalize_rel(entry_path, root)
        if entry_rel not in modules:
            available_rel_paths.add(entry_rel)
            modules[entry_rel] = analyze_single_file(
                entry_path, root, available_rel_paths
            )
        modules = _filter_reachable(modules, entry_rel)

    # Build directed graph: edge (child -> parent) so topological sort is bottom-up
    graph = nx.DiGraph()
    for rel_path in sorted(modules.keys()):
        graph.add_node(rel_path)

    all_edges: list[tuple[str, str]] = []
    for rel_path in sorted(modules.keys()):
        for dep in modules[rel_path].dependencies:
            if dep in modules:
                graph.add_edge(dep, rel_path)
                all_edges.append((dep, rel_path))

    broken_cycles = _break_cycles_deterministically(graph)

    # Lexicographical topological sort guarantees deterministic bottom-up order
    bottom_up_order: list[str] = list(nx.lexicographical_topological_sort(graph))

    return ProjectAnalysis(
        project_root=root,
        entry_file=entry_rel,
        modules=modules,
        bottom_up_order=bottom_up_order,
        edges=all_edges,
        broken_cycles=broken_cycles,
    )
