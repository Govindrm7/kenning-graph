"""gRPC boundary extractor: link client call sites to server handlers through the .proto contract.

Graphify has no edges between services (notes/graphify_findings.md). This module reads the
proto service definitions, then finds, per language, where each service is served and where its
methods are called. Everything is text and regex based (no execution, no build), so it works on
any checkout; results carry a confidence:

- EXTRACTED: the server registration or client constructor names the proto service exactly, and
  the handler or call names one of that service's methods.
- INFERRED: a method call on a variable whose client type was matched by name only.

Languages: Go, Python, JavaScript and TypeScript, Java, C#, C++ (servers). Patterns come from
Online Boutique and the OpenTelemetry Demo; unmatched styles are simply not reported.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

# ---------------------------------------------------------------- proto parsing


@dataclass(frozen=True, slots=True)
class Rpc:
    service: str
    method: str
    request: str
    response: str
    client_streaming: bool
    server_streaming: bool


@dataclass(frozen=True, slots=True)
class ProtoService:
    package: str
    name: str
    rpcs: tuple[Rpc, ...]
    file: str
    line: int


_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
_PACKAGE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.M)
_SERVICE = re.compile(r"\bservice\s+(\w+)\s*\{")
_RPC = re.compile(
    r"\brpc\s+(\w+)\s*\(\s*(stream\s+)?([\w.]+)\s*\)\s*returns\s*\(\s*(stream\s+)?([\w.]+)\s*\)"
)


def _blank_comments(text: str) -> str:
    """Remove comments but keep newlines, so line numbers stay correct."""
    return _COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def parse_proto(text: str, file: str) -> list[ProtoService]:
    clean = _blank_comments(text)
    package_match = _PACKAGE.search(clean)
    package = package_match.group(1) if package_match else ""
    services = []
    for match in _SERVICE.finditer(clean):
        depth, end = 1, match.end()
        while end < len(clean) and depth:
            depth += {"{": 1, "}": -1}.get(clean[end], 0)
            end += 1
        body = clean[match.end() : end]
        rpcs = tuple(
            Rpc(
                match.group(1),
                r.group(1),
                r.group(3),
                r.group(5),
                bool(r.group(2)),
                bool(r.group(4)),
            )
            for r in _RPC.finditer(body)
        )
        line = clean.count("\n", 0, match.start()) + 1
        services.append(ProtoService(package, match.group(1), rpcs, file, line))
    return services


def unique_services(services: Iterable[ProtoService]) -> dict[str, ProtoService]:
    """Collapse vendored copies of the same proto: one entry per service name, first file wins."""
    found: dict[str, ProtoService] = {}
    for service in sorted(services, key=lambda s: (s.file.count("/"), s.file)):
        found.setdefault(service.name, service)
    return found


# ---------------------------------------------------------------- code scanning


@dataclass(frozen=True, slots=True)
class Site:
    service: str
    method: str  # "" for a client constructed with no matched call
    file: str
    line: int
    function: str  # enclosing function, best effort
    language: str
    confidence: str


def lower_first(name: str) -> str:
    return name[:1].lower() + name[1:]


_LANG = {
    ".go": "go",
    ".py": "python",
    ".js": "js",
    ".mjs": "js",
    ".ts": "js",
    ".tsx": "js",
    ".java": "java",
    ".kt": "kotlin",
    ".cs": "csharp",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".h": "cpp",
}


def language_of(path: str) -> str:
    dot = path.rfind(".")
    return _LANG.get(path[dot:], "") if dot >= 0 else ""


_FUNC_DEF = re.compile(
    r"^\s*(?:"
    r"func\s+(?:\([^)]*\)\s*)?(?P<go>\w+)\s*\("
    r"|(?:async\s+)?def\s+(?P<py>\w+)\s*\("
    r"|(?:export\s+)?(?:async\s+)?function\s*\*?\s*(?P<js>\w+)\s*\("
    r"|(?:export\s+)?(?:const|let)\s+(?P<arrow>\w+)\s*=\s*(?:async\s*)?\("
    r"|(?:(?:public|private|protected|internal|static|override|async|final|virtual|synchronized)\s+)+"
    r"[\w<>\[\],.?\s]*?\b(?P<method>\w+)\s*\("
    r"|(?:static\s+)?(?:async\s+)?(?P<jsmethod>[a-zA-Z_]\w*)\s*\([^)]*\)\s*\{"
    r")"
)
_NOT_FUNCTIONS = {"if", "for", "while", "switch", "catch", "return", "function", "else"}


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def enclosing_function(lines: list[str], index: int) -> str:
    """Nearest function definition above the line that is less indented than it, or ""."""
    depth = _indent(lines[index]) if index < len(lines) else 0
    for back in range(index - 1, max(-1, index - 400), -1):
        line = lines[back]
        if not line.strip() or _indent(line) >= depth:
            continue
        match = _FUNC_DEF.match(line)
        if match:
            name = next((g for g in match.groups() if g), "")
            if name and name not in _NOT_FUNCTIONS:
                return name
    return ""


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


_GO_REGISTER = re.compile(r"\bRegister(\w+)Server\s*\(")


def go_registrations(text: str) -> set[str]:
    """Service names a Go file registers; a Go package spans several files in one folder."""
    return set(_GO_REGISTER.findall(text))


def find_servers(
    path: str,
    text: str,
    services: dict[str, ProtoService],
    go_registered: set[str] | None = None,
) -> list[Site]:
    """Handler sites for services this file registers or implements.

    For Go, pass the services registered anywhere in the file's package (`go_registrations` over
    every file in the folder), because handlers often live in a different file than the call.
    """
    lang = language_of(path)
    sites: list[Site] = []

    def add(service: str, method: str, offset: int, function: str = "") -> None:
        line = _line_of(text, offset)
        sites.append(Site(service, method, path, line, function or method, lang, "EXTRACTED"))

    for name, service in services.items():
        methods = {r.method for r in service.rpcs}
        registered = go_registered if go_registered is not None else go_registrations(text)
        if lang == "go" and name in registered:
            for m in re.finditer(r"^func\s+\(\w+\s+\*?\w+\)\s+(\w+)\s*\(", text, re.M):
                if m.group(1) in methods:
                    add(name, m.group(1), m.start())
        elif lang == "python" and re.search(rf"\b{name}Servicer\b", text):
            for m in re.finditer(r"^\s+def\s+(\w+)\s*\(\s*self", text, re.M):
                if m.group(1) in methods:
                    add(name, m.group(1), m.start())
        elif lang == "java" and re.search(
            rf"\b{name}Grpc\.{name}ImplBase\b|\b{name}ImplBase\b", text
        ):
            lowered = {lower_first(x): x for x in methods}
            for m in re.finditer(r"public\s+void\s+(\w+)\s*\(", text):
                if m.group(1) in lowered:
                    add(name, lowered[m.group(1)], m.start(), m.group(1))
        elif lang == "csharp" and re.search(rf"\b{name}\.{name}Base\b|\b{name}Base\b", text):
            for m in re.finditer(r"\boverride\s+[^(]*?\b(\w+)\s*\(", text):
                if m.group(1) in methods:
                    add(name, m.group(1), m.start())
        elif lang == "cpp" and re.search(rf"\b{name}::Service\b", text):
            for m in re.finditer(r"\bStatus\s+(\w+)\s*\(", text):
                if m.group(1) in methods:
                    add(name, m.group(1), m.start())
        elif lang == "js":
            reg = re.search(
                rf"addService\s*\(\s*[\w.]*\b{name}\.service\s*,\s*(\{{.*?\}}|\w+)", text, re.S
            )
            if not reg:
                continue
            target = reg.group(1)
            lowered = {lower_first(x): x for x in methods}
            if target.startswith("{"):
                for entry in re.finditer(r"(\w+)\s*(?::\s*([\w.]+))?", target[1:-1]):
                    parts = (entry.group(2) or entry.group(1)).split(".")
                    while len(parts) > 1 and parts[-1] in {"bind", "call", "apply"}:
                        parts.pop()
                    key, value = entry.group(1), parts[-1]
                    if key not in lowered:
                        continue
                    definition = re.search(
                        rf"(?:function\s+{value}\s*\(|static\s+{value}\s*\(|\b{value}\s*=|"
                        rf"^\s*(?:async\s+)?{value}\s*\()",
                        text,
                        re.M,
                    )
                    add(
                        name, lowered[key], definition.start() if definition else reg.start(), value
                    )
            else:
                add(name, "", reg.start())
    return sites


def find_clients(path: str, text: str, services: dict[str, ProtoService]) -> list[Site]:
    """Client constructions and method calls for each proto service in this file."""
    lang = language_of(path)
    lines = text.splitlines()
    sites: list[Site] = []

    def add(service: str, method: str, offset: int, confidence: str) -> None:
        index = _line_of(text, offset) - 1
        func = enclosing_function(lines, index)
        sites.append(Site(service, method, path, index + 1, func, lang, confidence))

    for name, service in services.items():
        methods = {r.method for r in service.rpcs}
        lowered = {lower_first(x): x for x in methods}
        if lang == "go":
            ctor = rf"\bNew{name}Client\s*\("
            for m in re.finditer(ctor + r"[^()]*\)\s*\.\s*(\w+)\s*\(", text):
                if m.group(1) in methods:
                    add(name, m.group(1), m.start(), "EXTRACTED")
            names = re.findall(r"([\w.]+)\s*:?=\s*[\w.]*New" + name + r"Client\s*\(", text)
            calls = _var_calls(text, names, methods, str)
        elif lang == "python":
            names = re.findall(rf"([\w.]+)\s*=\s*[\w.]*{name}Stub\s*\(", text)
            calls = _var_calls(text, names, methods, str)
        elif lang == "js":
            names = re.findall(rf"(\w+)\s*=\s*new\s+[\w.]*\b{name}(?:Client)?\s*\(", text)
            calls = _var_calls(text, names, set(lowered), lowered.__getitem__)
        elif lang == "java":
            names = re.findall(rf"(\w+)\s*=\s*[\w.]*{name}Grpc\.new\w*Stub\s*\(", text)
            names += re.findall(rf"\b{name}(?:Blocking|Future)?Stub\s+(\w+)\s*[;,)=]", text)
            calls = _var_calls(text, names, set(lowered), lowered.__getitem__)
        elif lang == "csharp":
            names = re.findall(rf"(\w+)\s*=\s*new\s+[\w.]*\b{name}(?:\.{name})?Client\s*\(", text)
            async_methods = {f"{x}Async": x for x in methods} | {x: x for x in methods}
            calls = _var_calls(text, names, set(async_methods), async_methods.__getitem__)
        else:
            continue
        for method, offset in calls:
            add(name, method, offset, "EXTRACTED")
        constructed = re.search(_CONSTRUCTOR[lang].format(name=name), text)
        if constructed and not any(s.service == name and s.method for s in sites):
            add(name, "", constructed.start(), "EXTRACTED")
    return sites


_CONSTRUCTOR = {
    "go": r"\bNew{name}Client\s*\(",
    "python": r"\b{name}Stub\s*\(",
    "js": r"\bnew\s+[\w.]*\b{name}(?:Client)?\s*\(",
    "java": r"\b{name}Grpc\.new\w*Stub\s*\(|\b{name}(?:Blocking|Future)?Stub\s+\w+\s*[;,)=]",
    "csharp": r"\bnew\s+[\w.]*\b{name}(?:\.{name})?Client\s*\(",
}

# Optional chained configuration calls between a client variable and the RPC method, such as
# Java stubs' .withDeadlineAfter(timeout, unit).
_CHAIN = r"(?:\s*\.\s*with\w*\s*\([^;{}]*?\))*"


def _var_calls(
    text: str, names: list[str], methods: set[str], to_rpc: Callable[[str], str]
) -> list[tuple[str, int]]:
    """Calls `<var>.<method>(` for variables assigned a client. Fields match by their last part."""
    found = []
    for var in dict.fromkeys(n.split(".")[-1] for n in names):
        for m in re.finditer(rf"\b{re.escape(var)}{_CHAIN}\s*\.\s*(\w+)\s*\(", text):
            if m.group(1) in methods:
                found.append((to_rpc(m.group(1)), m.start()))
    return found
