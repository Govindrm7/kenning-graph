"""CODEOWNERS resolution: GitHub documentation examples plus real Grafana shapes."""

from __future__ import annotations

from pathlib import Path

import pytest

from kenning.ownership import load_rules, parse_codeowners, resolve

# Adapted from the example file in GitHub's "About code owners" documentation.
GITHUB_EXAMPLE = """
# Global owners
*       @global-owner1 @global-owner2
*.js    @js-owner #This is an inline comment.
*.go docs@example.com
*.txt @octo-org/octocats
/build/logs/ @doctocat
docs/*  docs@example.com
apps/ @octocat
/docs/ @doctocat
/scripts/ @doctocat @octocat
**/logs @octocat
/apps/ @octocat
/apps/github
"""


@pytest.mark.parametrize(
    ("path", "owners"),
    [
        ("README.md", ("@global-owner1", "@global-owner2")),
        ("src/app.js", ("@js-owner",)),  # later *.js beats the global rule; comment dropped
        ("main.go", ("docs@example.com",)),
        ("build/logs/today.log", ("@octocat",)),  # **/logs (later) beats /build/logs/
        ("docs/getting-started.md", ("@doctocat",)),  # /docs/ (later) beats docs/*
        ("docs/build-app/troubleshooting.md", ("@doctocat",)),
        ("scripts/run.sh", ("@doctocat", "@octocat")),
        ("deeply/nested/logs/x.txt", ("@octocat",)),  # **/logs at any depth, covers contents
        ("apps/web/index.html", ("@octocat",)),
        ("apps/github/readme.md", ()),  # a rule with no owners makes the path unowned
    ],
)
def test_github_documentation_examples(path: str, owners: tuple[str, ...]) -> None:
    assert resolve(parse_codeowners(GITHUB_EXAMPLE), path).owners == owners


def test_single_star_does_not_cross_folders() -> None:
    rules = parse_codeowners("docs/* @a\n")
    assert resolve(rules, "docs/x.md").owners == ("@a",)
    assert resolve(rules, "docs/sub/x.md").owners == ()


def test_double_star_inside_anchored_pattern() -> None:
    # Shape taken from Grafana's CODEOWNERS (line 597 at 7b66d77d).
    rules = parse_codeowners("/packages/grafana-data/src/**/*logs* @grafana/observability-logs\n")
    assert resolve(rules, "packages/grafana-data/src/utils/logsUtils.ts").owners == (
        "@grafana/observability-logs",
    )
    # Trailing `*`: a folder named like *logs* does not pull in its contents (like docs/*).
    assert resolve(rules, "packages/grafana-data/src/logs/a/b.ts").owners == ()
    assert resolve(rules, "packages/other/src/logs.ts").owners == ()


def test_explain_names_the_deciding_and_overridden_rules() -> None:
    rules = parse_codeowners("* @all\n*_mig.go @backend\n/pkg/ualert/ @alerting\n")
    result = resolve(rules, "pkg/ualert/x_mig.go")
    assert result.owners == ("@alerting",)
    assert result.deciding_rule is not None and result.deciding_rule.line == 3
    assert [r.line for r in result.overridden] == [1, 2]
    assert "overrides line 1 *, line 2 *_mig.go" in result.explain()


def test_negation_lines_are_ignored_and_unmatched_paths_are_unowned() -> None:
    rules = parse_codeowners("/src/ @a\n!/src/skip.go @b\n")
    assert resolve(rules, "src/skip.go").owners == ("@a",)
    assert resolve(rules, "other/file.go").deciding_rule is None


def test_load_rules_prefers_dot_github(tmp_path: Path) -> None:
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "CODEOWNERS").write_text("* @from-github-dir\n")
    (tmp_path / "CODEOWNERS").write_text("* @from-root\n")
    assert resolve(load_rules(tmp_path), "a.txt").owners == ("@from-github-dir",)
    assert load_rules(tmp_path / "missing") == []


def test_trailing_wildcard_folder_is_reported_as_ambiguous() -> None:
    # Shape of Grafana's /devenv/docker/blocks/elastic* rule (20 files disagree at 7b66d77d).
    rules = parse_codeowners("/blocks/elastic* @ds\n")
    result = resolve(rules, "blocks/elastic/docker-compose.yaml")
    assert result.owners == ()
    assert result.ambiguous_owners == ("@ds",)
    assert "ambiguous" in result.explain()
    assert resolve(rules, "blocks/elastic.yaml").ambiguous_owners is None
