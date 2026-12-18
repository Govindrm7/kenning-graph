"""Command line entry point: `kenning [--suite NAME] <command>`.

Commands:
  suites        list eval suites (targets)
  validate      check a suite's questions and ground truth against its pinned target
  fetch         clone or update a suite's target at its pinned commit (and Tier 7 commits)
  build-graph   build the Graphify graph for a suite, at the pinned or an older commit
  stats         summarize a Graphify graph.json
  run           run eval arms (needs --confirm-spend unless --dry-run)
  review        write or refresh the blind review sheet for a run
  blind-export  split a review sheet into arm free, redacted chunks for graders
  blind-import  merge graders' files back into the review sheet
  report        print and save the tier by arm report for a run
  audit         sample edges for a hand precision check, or summarize a finished audit
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from kenning import __version__, edge_audit, graph_stats, targets
from kenning.evaluation import blind
from kenning.evaluation.grading import build_review_entries, load_final_grades, write_review_sheet
from kenning.evaluation.questions import (
    QuestionError,
    QuestionSet,
    load_questions,
    target_commit,
    verify_against_target,
)
from kenning.evaluation.report import build_report
from kenning.evaluation.runner import (
    PROMPT_VERSION,
    RunMeta,
    append_record,
    build_command,
    build_prompt,
    completed_keys,
    load_records,
    run_question,
)
from kenning.evaluation.workspace import ARMS, WorkspaceError, build_workspace, tool_version
from kenning.paths import (
    DEFAULT_SUITE,
    REPO_ROOT,
    RESULTS_DIR,
    available_suites,
    graph_dir_for,
    suite_questions,
    workspaces_root,
)

DEFAULT_MODEL = "claude-sonnet-5-5"


@dataclass(frozen=True, slots=True)
class Suite:
    name: str
    questions_path: Path
    qs: QuestionSet
    target_dir: Path


def _suite(args: argparse.Namespace, name: str | None = None) -> Suite:
    suite_name = name or args.suite
    path: Path = args.questions or suite_questions(suite_name)
    if not path.exists():
        raise SystemExit(f"no questions for suite {suite_name!r} at {path}")
    qs = load_questions(path)
    if args.target is not None:
        target_dir = args.target
    elif qs.local_dir:
        target_dir = REPO_ROOT / qs.local_dir
    else:
        raise SystemExit(f"{path}: target.local_dir is missing; pass --target")
    return Suite(suite_name, path, qs, target_dir)


def _checked(suite: Suite) -> Suite:
    """Refuse to continue if the target is not at the pinned commit or ground truth is off."""
    head = target_commit(suite.target_dir)
    if head != suite.qs.commit:
        raise SystemExit(
            f"{suite.target_dir} is at {head}, questions are pinned to {suite.qs.commit}; "
            f"run: kenning --suite {suite.name} fetch"
        )
    findings = verify_against_target(suite.qs, suite.target_dir)
    if findings:
        raise SystemExit(
            "ground truth does not match the target:\n  " + "\n  ".join(map(str, findings))
        )
    return suite


def _known_files(target_dir: Path) -> frozenset[str] | None:
    """Tracked files of the target, so file citations can be checked against reality."""
    try:
        out = subprocess.run(
            ["git", "-C", str(target_dir), "ls-files"],  # noqa: S607
            capture_output=True,
            text=True,
            timeout=60,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return frozenset(line for line in out.splitlines() if line)


def cmd_suites(args: argparse.Namespace) -> int:
    for name in available_suites():
        qs = load_questions(suite_questions(name))
        print(f"{name}: {len(qs.questions)} questions, target {qs.repo} @ {qs.commit[:8]}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    try:
        suite = _checked(_suite(args))
    except QuestionError as exc:
        print(exc, file=sys.stderr)
        return 1
    counts = ", ".join(f"tier {t}: {n}" for t, n in suite.qs.tier_counts().items())
    print(
        f"ok: {suite.name}: {len(suite.qs.questions)} questions ({counts}), "
        "all cited paths, symbols and commits found"
    )
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    suite = _suite(args)
    stale = [q.graph_commit for q in suite.qs.questions if q.graph_commit]
    head = targets.fetch_target(suite.qs.repo, suite.target_dir, [suite.qs.commit, *stale])
    print(
        f"{suite.name}: {suite.target_dir} at {head[:8]} ({len(set(stale))} older commits fetched)"
    )
    return 0


def cmd_build_graph(args: argparse.Namespace) -> int:
    suite = _suite(args)
    if args.commit and args.commit != suite.qs.commit:
        out = targets.build_graph_at(suite.target_dir, suite.name, args.commit)
    else:
        _checked(suite)
        out = targets.build_graph(suite.target_dir)
    print(f"graph: {out / 'graph.json'}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    suite = _checked(_suite(args))
    arms = [ARMS[name] for name in args.arms.split(",")]
    wanted = None if args.questions_filter == "all" else set(args.questions_filter.split(","))
    questions = [q for q in suite.qs.questions if wanted is None or q.id in wanted]
    if wanted and len(questions) != len(wanted):
        missing = wanted - {q.id for q in questions}
        raise SystemExit(f"unknown question ids: {', '.join(sorted(missing))}")

    run_id = args.run_id or f"{suite.name}-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}"
    results = RESULTS_DIR / f"{run_id}.jsonl"
    done = completed_keys(results)
    # Interleave arms inside each question so time of day and service load affect arms equally.
    plan = [
        (repeat, q, arm)
        for repeat in range(1, args.repeats + 1)
        for q in questions
        for arm in arms
        if (q.id, arm.name, repeat) not in done
    ]
    max_spend = len(plan) * args.budget
    print(
        f"run {run_id}: {len(plan)} runs to do ({len(done)} already done), model {args.model}, "
        f"max spend ${max_spend:.2f} (budget ${args.budget:.2f} per run)",
        flush=True,
    )
    if not plan:
        return 0
    if not args.dry_run and not args.confirm_spend:
        print("refusing to spend without --confirm-spend (or use --dry-run)", file=sys.stderr)
        return 2

    meta = RunMeta(
        run_id=run_id,
        model=args.model,
        target_repo=suite.qs.repo,
        target_commit=suite.qs.commit,
        graphify_version=tool_version("graphify"),
        claude_version=tool_version("claude"),
        kenning_version=__version__,
        prompt_version=PROMPT_VERSION,
        max_budget_usd=args.budget,
        suite=suite.name,
        backend=args.backend,
    )
    if not args.dry_run:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        meta_file = RESULTS_DIR / f"{run_id}.meta.json"
        meta_file.write_text(json.dumps(asdict(meta), indent=2, sort_keys=True), encoding="utf-8")

    root = workspaces_root() / run_id
    for index, (repeat, question, arm) in enumerate(plan, start=1):
        dest = root / arm.name / f"{question.id}-r{repeat}"
        graph_dir = graph_dir_for(
            suite.target_dir, suite.name, suite.qs.commit, question.graph_commit
        )
        try:
            workspace = build_workspace(
                arm=arm,
                target_root=suite.target_dir,
                commit=suite.qs.commit,
                dest=dest,
                graph_dir=graph_dir,
                graph_commit=question.graph_commit,
            )
        except WorkspaceError as exc:
            print(
                f"[{index}/{len(plan)}] {question.id} {arm.name}: workspace failed: {exc}",
                file=sys.stderr,
            )
            return 1
        try:
            if args.dry_run:
                cmd = build_command(
                    prompt=build_prompt(question),
                    arm=arm,
                    model=args.model,
                    max_budget_usd=args.budget,
                )
                shown = " ".join(c if c != cmd[2] else '"<prompt>"' for c in cmd)
                print(
                    f"[{index}/{len(plan)}] {question.id} {arm.name} r{repeat}: ok -> {shown}",
                    flush=True,
                )
                continue
            record = run_question(
                question=question,
                workspace=workspace,
                repeat=repeat,
                meta=meta,
                timeout_s=args.timeout,
            )
            append_record(results, record)
            status = "ERROR " + record.error[:80] if record.is_error else "done"
            cost = f"${record.cost_usd:.3f}" if record.cost_usd is not None else "$?"
            print(
                f"[{index}/{len(plan)}] {question.id} {arm.name} r{repeat}: {status}, "
                f"{record.tool_call_total} tool calls, {record.wall_seconds}s, {cost}",
                flush=True,
            )
        finally:
            if not args.keep_workspaces:
                shutil.rmtree(dest, ignore_errors=True)
    if not args.keep_workspaces:
        shutil.rmtree(root, ignore_errors=True)
    if not args.dry_run:
        print(f"results: {results}\nnext: kenning --suite {suite.name} review {run_id}")
    return 0


def _run_files(run_id: str) -> tuple[Path, Path, Path, Path]:
    return (
        RESULTS_DIR / f"{run_id}.jsonl",
        RESULTS_DIR / f"{run_id}.review.yaml",
        RESULTS_DIR / f"{run_id}.report.md",
        RESULTS_DIR / f"{run_id}.meta.json",
    )


def _run_suite(args: argparse.Namespace, meta: dict[str, object] | None) -> Suite:
    """The suite a run belongs to: from its metadata when recorded, else --suite."""
    name = str(meta.get("suite") or "") if meta else ""
    return _suite(args, name or None)


def cmd_review(args: argparse.Namespace) -> int:
    results, review, _, meta_file = _run_files(args.run_id)
    records = load_records(results)
    if not records:
        raise SystemExit(f"no records in {results}")
    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else None
    suite = _run_suite(args, meta)
    entries = build_review_entries(records, suite.qs.by_id(), _known_files(suite.target_dir))
    kept = write_review_sheet(review, entries)
    print(f"wrote {review} ({len(records)} entries, {kept} existing grades kept)")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    results, review, report, meta_file = _run_files(args.run_id)
    records = load_records(results)
    if not records:
        raise SystemExit(f"no records in {results}")
    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else None
    suite = _run_suite(args, meta)
    text = build_report(
        records,
        suite.qs.by_id(),
        load_final_grades(review),
        meta,
        _known_files(suite.target_dir),
    )
    report.write_text(text, encoding="utf-8")
    print(text)
    return 0


def cmd_blind_export(args: argparse.Namespace) -> int:
    _, review, _, _ = _run_files(args.run_id)
    if not review.exists():
        raise SystemExit(f"no review sheet at {review}; run: kenning review {args.run_id}")
    for path in blind.export_chunks(review, args.out, args.chunks):
        print(f"wrote {path}")
    return 0


def cmd_blind_import(args: argparse.Namespace) -> int:
    _, review, _, _ = _run_files(args.run_id)
    count = blind.import_grades(review, list(args.grades), args.label)
    print(f"imported {count} grades into {review}")
    return 0


def cmd_audit_sample(args: argparse.Namespace) -> int:
    suite = _suite(args)
    graph = json.loads(args.graph.read_text(encoding="utf-8"))
    sample, population = edge_audit.sample_edges(
        graph,
        confidence=args.confidence,
        size=args.size,
        seed=args.seed,
        source_root=suite.target_dir,
    )
    if args.out.exists() and not args.force:
        raise SystemExit(f"{args.out} exists; pass --force to overwrite (verdicts would be lost)")
    edge_audit.write_audit_sheet(args.out, sample, population, args.seed)
    print(f"wrote {args.out}: {len(sample)} of {population} {args.confidence} edges")
    return 0


def cmd_audit_summary(args: argparse.Namespace) -> int:
    print(json.dumps(edge_audit.summarize_audit(args.sheet), indent=2, sort_keys=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kenning", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=f"kenning {__version__}")
    parser.add_argument("--suite", default=DEFAULT_SUITE, help="eval target, see: kenning suites")
    parser.add_argument("--questions", type=Path, default=None, help="override questions file")
    parser.add_argument("--target", type=Path, default=None, help="override target checkout")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("suites", help="list eval suites").set_defaults(func=cmd_suites)
    sub.add_parser("validate", help="check questions and ground truth").set_defaults(
        func=cmd_validate
    )
    sub.add_parser("fetch", help="fetch the suite's target at its pinned commit").set_defaults(
        func=cmd_fetch
    )
    build = sub.add_parser("build-graph", help="build the Graphify graph for the suite")
    build.add_argument("--commit", default=None, help="older commit for stale index questions")
    build.set_defaults(func=cmd_build_graph)

    stats = sub.add_parser("stats", help="summarize a Graphify graph.json")
    stats.add_argument("rest", nargs=argparse.REMAINDER)
    stats.set_defaults(func=lambda a: graph_stats.main(a.rest))

    run = sub.add_parser("run", help="run eval arms")
    run.add_argument("--arms", default="arm1,arm2", help="comma separated: " + ",".join(ARMS))
    run.add_argument("--only", dest="questions_filter", default="all", help="question ids, or all")
    run.add_argument("--repeats", type=int, default=3)
    run.add_argument("--model", default=DEFAULT_MODEL)
    run.add_argument("--budget", type=float, default=2.0, help="max USD per single run")
    run.add_argument("--timeout", type=int, default=900, help="seconds per single run")
    run.add_argument("--run-id", default=None, help="reuse to resume an interrupted run")
    run.add_argument("--dry-run", action="store_true", help="build workspaces, call nothing")
    run.add_argument("--confirm-spend", action="store_true", help="allow paid agent calls")
    run.add_argument("--keep-workspaces", action="store_true")
    run.add_argument(
        "--backend",
        choices=("anthropic", "ollama"),
        default="anthropic",
        help="ollama: local model server at localhost:11434 (use --model qwen3:8b)",
    )
    run.set_defaults(func=cmd_run)

    audit = sub.add_parser("audit", help="edge precision audit").add_subparsers(
        dest="audit_command", required=True
    )
    sample = audit.add_parser("sample", help="write an audit sheet of randomly sampled edges")
    sample.add_argument("graph", type=Path)
    sample.add_argument("--out", type=Path, required=True)
    sample.add_argument("--confidence", default="INFERRED")
    sample.add_argument("--size", type=int, default=50)
    sample.add_argument("--seed", type=int, default=20261216)
    sample.add_argument("--force", action="store_true")
    sample.set_defaults(func=cmd_audit_sample)
    summary = audit.add_parser("summary", help="precision from a filled in audit sheet")
    summary.add_argument("sheet", type=Path)
    summary.set_defaults(func=cmd_audit_summary)

    exp = sub.add_parser("blind-export", help="arm free, redacted chunks for blind graders")
    exp.add_argument("run_id")
    exp.add_argument("--out", type=Path, required=True)
    exp.add_argument("--chunks", type=int, default=3)
    exp.set_defaults(func=cmd_blind_export)
    imp = sub.add_parser("blind-import", help="merge blind graders' files into the review sheet")
    imp.add_argument("run_id")
    imp.add_argument("grades", type=Path, nargs="+")
    imp.add_argument("--label", default="first pass, blind grader")
    imp.set_defaults(func=cmd_blind_import)

    for name, func, text in (
        ("review", cmd_review, "write the blind review sheet"),
        ("report", cmd_report, "build the tier by arm report"),
    ):
        p = sub.add_parser(name, help=text)
        p.add_argument("run_id")
        p.set_defaults(func=func)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    result: int = args.func(args)
    return result


if __name__ == "__main__":
    raise SystemExit(main())
