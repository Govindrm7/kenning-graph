"""Command line entry point: `kenning <command>`.

Commands:
  validate   check questions.yaml structure and ground truth against the pinned target
  stats      summarize a Graphify graph.json
  run        run eval arms (paid unless --dry-run; needs --confirm-spend)
  review     write or refresh the blind review sheet for a run
  report     print and save the tier by arm report for a run
  audit      sample edges for a hand precision check, or summarize a finished audit
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from kenning import __version__, edge_audit, graph_stats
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
from kenning.paths import DEFAULT_TARGET, QUESTIONS_FILE, RESULTS_DIR, workspaces_root

DEFAULT_MODEL = "claude-sonnet-5-5"


def _load_checked(questions: Path, target: Path) -> QuestionSet:
    """Load questions and refuse to continue if ground truth does not match the target."""
    qs = load_questions(questions)
    head = target_commit(target)
    if head != qs.commit:
        raise SystemExit(
            f"target is at {head}, questions are pinned to {qs.commit}; run scripts/setup_target.sh"
        )
    findings = verify_against_target(qs, target)
    if findings:
        raise SystemExit(
            "ground truth does not match the target:\n  " + "\n  ".join(map(str, findings))
        )
    return qs


def cmd_validate(args: argparse.Namespace) -> int:
    try:
        qs = _load_checked(args.questions, args.target)
    except QuestionError as exc:
        print(exc, file=sys.stderr)
        return 1
    counts = ", ".join(f"tier {t}: {n}" for t, n in qs.tier_counts().items())
    print(f"ok: {len(qs.questions)} questions ({counts}), all cited paths and symbols found")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    qs = _load_checked(args.questions, args.target)
    arms = [ARMS[name] for name in args.arms.split(",")]
    wanted = None if args.questions_filter == "all" else set(args.questions_filter.split(","))
    questions = [q for q in qs.questions if wanted is None or q.id in wanted]
    if wanted and len(questions) != len(wanted):
        missing = wanted - {q.id for q in questions}
        raise SystemExit(f"unknown question ids: {', '.join(sorted(missing))}")

    run_id = args.run_id or datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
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
        f"max spend ${max_spend:.2f} (budget ${args.budget:.2f} per run)"
    )
    if not plan:
        return 0
    if not args.dry_run and not args.confirm_spend:
        print("refusing to spend without --confirm-spend (or use --dry-run)", file=sys.stderr)
        return 2

    meta = RunMeta(
        run_id=run_id,
        model=args.model,
        target_repo=qs.repo,
        target_commit=qs.commit,
        graphify_version=tool_version("graphify"),
        claude_version=tool_version("claude"),
        kenning_version=__version__,
        prompt_version=PROMPT_VERSION,
        max_budget_usd=args.budget,
    )
    if not args.dry_run:
        meta_file = RESULTS_DIR / f"{run_id}.meta.json"
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        meta_file.write_text(json.dumps(asdict(meta), indent=2, sort_keys=True), encoding="utf-8")

    root = workspaces_root() / run_id
    graph_dir = args.target / "graphify-out"
    for index, (repeat, question, arm) in enumerate(plan, start=1):
        dest = root / arm.name / f"{question.id}-r{repeat}"
        try:
            workspace = build_workspace(
                arm=arm, target_root=args.target, commit=qs.commit, dest=dest, graph_dir=graph_dir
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
                print(f"[{index}/{len(plan)}] {question.id} {arm.name} r{repeat}: ok -> {shown}")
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
                f"{record.tool_call_total} tool calls, {record.wall_seconds}s, {cost}"
            )
        finally:
            if not args.keep_workspaces:
                shutil.rmtree(dest, ignore_errors=True)
    if not args.keep_workspaces:
        shutil.rmtree(root, ignore_errors=True)
    if not args.dry_run:
        print(f"results: {results}\nnext: kenning review {run_id}")
    return 0


def _run_files(run_id: str) -> tuple[Path, Path, Path, Path]:
    return (
        RESULTS_DIR / f"{run_id}.jsonl",
        RESULTS_DIR / f"{run_id}.review.yaml",
        RESULTS_DIR / f"{run_id}.report.md",
        RESULTS_DIR / f"{run_id}.meta.json",
    )


def cmd_review(args: argparse.Namespace) -> int:
    results, review, _, _ = _run_files(args.run_id)
    records = load_records(results)
    if not records:
        raise SystemExit(f"no records in {results}")
    qs = load_questions(args.questions)
    kept = write_review_sheet(review, build_review_entries(records, qs.by_id()))
    print(f"wrote {review} ({len(records)} entries, {kept} existing grades kept)")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    results, review, report, meta_file = _run_files(args.run_id)
    records = load_records(results)
    if not records:
        raise SystemExit(f"no records in {results}")
    qs = load_questions(args.questions)
    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else None
    text = build_report(records, qs.by_id(), load_final_grades(review), meta)
    report.write_text(text, encoding="utf-8")
    print(text)
    return 0


def cmd_audit_sample(args: argparse.Namespace) -> int:
    graph = json.loads(args.graph.read_text(encoding="utf-8"))
    sample, population = edge_audit.sample_edges(
        graph, confidence=args.confidence, size=args.size, seed=args.seed, source_root=args.target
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
    parser.add_argument("--questions", type=Path, default=QUESTIONS_FILE)
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("validate", help="check questions and ground truth").set_defaults(
        func=cmd_validate
    )

    stats = sub.add_parser("stats", help="summarize a Graphify graph.json")
    stats.add_argument("rest", nargs=argparse.REMAINDER)
    stats.set_defaults(func=lambda a: graph_stats.main(a.rest))

    run = sub.add_parser("run", help="run eval arms")
    run.add_argument("--arms", default="arm1,arm2", help="comma separated: " + ",".join(ARMS))
    run.add_argument(
        "--only",
        dest="questions_filter",
        default="all",
        help="comma separated question ids, or all",
    )
    run.add_argument("--repeats", type=int, default=3)
    run.add_argument("--model", default=DEFAULT_MODEL)
    run.add_argument("--budget", type=float, default=1.0, help="max USD per single run")
    run.add_argument("--timeout", type=int, default=900, help="seconds per single run")
    run.add_argument("--run-id", default=None, help="reuse to resume an interrupted run")
    run.add_argument("--dry-run", action="store_true", help="build workspaces, call nothing")
    run.add_argument("--confirm-spend", action="store_true", help="allow paid agent calls")
    run.add_argument("--keep-workspaces", action="store_true")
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
