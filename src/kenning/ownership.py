"""Resolve CODEOWNERS the way GitHub does, and explain the answer.

GitHub rules (docs: "About code owners"):
- Patterns follow gitignore syntax, except `!` negation and `[ ]` ranges are not supported.
- The LAST matching line wins. A line with a pattern and no owners makes the path unowned.
- A pattern that matches a folder covers every file inside it, except when the pattern ends in a
  `*` wildcard: GitHub documents that `docs/*` matches `docs/a.md` but not `docs/sub/a.md`.
- A leading `/` anchors to the repo root; a pattern with a `/` in the middle is also anchored;
  otherwise it matches at any depth.

Why this exists: in calibration the baseline agent named a team from a broader rule that a later,
more specific rule overrides (Grafana T5-04). An exact resolver that also reports the overridden
rules turns that from guesswork into a lookup.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

CODEOWNERS_LOCATIONS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")


@dataclass(frozen=True, slots=True)
class Rule:
    line: int
    pattern: str
    owners: tuple[str, ...]
    regex: re.Pattern[str]
    dir_only: bool
    covers_contents: bool  # a matching folder covers its files (false for trailing `*`)

    def matches(self, path: str, gitignore_reading: bool = False) -> bool:
        """True if the rule covers path, directly or through a parent folder.

        gitignore_reading lets trailing `*` folder matches cover contents too, as plain gitignore
        would. GitHub documents the stricter reading; both are reported when they disagree.
        """
        parts = path.strip("/").split("/")
        if self.dir_only or self.covers_contents or gitignore_reading:
            for depth in range(1, len(parts)):
                if self.regex.fullmatch("/".join(parts[:depth])):
                    return True
        return not self.dir_only and self.regex.fullmatch("/".join(parts)) is not None


@dataclass(frozen=True, slots=True)
class Ownership:
    path: str
    owners: tuple[str, ...]  # empty: unowned (no rule, or a rule without owners)
    deciding_rule: Rule | None
    overridden: tuple[Rule, ...]  # earlier rules that also match, in file order
    # Owners under the plain gitignore reading, when it disagrees with GitHub's documented one.
    ambiguous_owners: tuple[str, ...] | None = None

    def explain(self) -> str:
        if self.deciding_rule is None:
            return f"{self.path}: no CODEOWNERS rule matches; unowned" + self._ambiguity_note()
        rule = self.deciding_rule
        who = " ".join(self.owners) or "nobody (rule lists no owners)"
        text = f"{self.path}: {who} (line {rule.line}: {rule.pattern})"
        if self.overridden:
            earlier = ", ".join(f"line {r.line} {r.pattern}" for r in self.overridden)
            text += f"; overrides {earlier}"
        return text + self._ambiguity_note()

    def _ambiguity_note(self) -> str:
        if self.ambiguous_owners is None:
            return ""
        other = " ".join(self.ambiguous_owners) or "nobody"
        return f" [ambiguous: a plain gitignore reading gives {other}]"


def _translate(body: str) -> str:
    """gitignore style glob to a regex body (no anchors)."""
    out: list[str] = []
    i = 0
    while i < len(body):
        if body.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif body.startswith("/**", i) and i + 3 == len(body):
            out.append("/.*")
            i += 3
        elif body.startswith("**", i):
            out.append(".*")
            i += 2
        elif body[i] == "*":
            out.append("[^/]*")
            i += 1
        elif body[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(body[i]))
            i += 1
    return "".join(out)


def compile_rule(line: int, pattern: str, owners: tuple[str, ...]) -> Rule:
    raw = pattern[1:] if pattern.startswith("\\#") else pattern  # escaped leading '#'
    dir_only = raw.endswith("/")
    body = raw.strip("/")
    anchored = raw.startswith("/") or "/" in body
    prefix = "" if anchored else "(?:.*/)?"
    covers_contents = dir_only or not body.endswith("*")
    regex = re.compile(prefix + _translate(body))
    return Rule(line, pattern, owners, regex, dir_only, covers_contents)


def parse_codeowners(text: str) -> list[Rule]:
    """Rules in file order. Blank lines and comments are skipped; inline comments removed."""
    rules: list[Rule] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        tokens = line.split()
        pattern, rest = tokens[0], tokens[1:]
        owners: list[str] = []
        for token in rest:
            if token.startswith("#"):
                break  # inline comment
            owners.append(token)
        if pattern.startswith("!"):
            continue  # negation is not supported by GitHub; such lines are ignored
        rules.append(compile_rule(number, pattern, tuple(owners)))
    return rules


def resolve(rules: list[Rule], path: str) -> Ownership:
    matching = [rule for rule in rules if rule.matches(path)]
    loose = [rule for rule in rules if rule.matches(path, gitignore_reading=True)]
    owners = matching[-1].owners if matching else ()
    loose_owners = loose[-1].owners if loose else ()
    ambiguous = loose_owners if loose_owners != owners else None
    if not matching:
        return Ownership(path, (), None, (), ambiguous)
    return Ownership(path, owners, matching[-1], tuple(matching[:-1]), ambiguous)


def load_rules(repo_root: Path) -> list[Rule]:
    """Rules from the first CODEOWNERS file GitHub would use, or an empty list."""
    for location in CODEOWNERS_LOCATIONS:
        candidate = repo_root / location
        if candidate.is_file():
            return parse_codeowners(candidate.read_text(encoding="utf-8", errors="replace"))
    return []
