"""Command line entry point.

    python -m recruitskill.cli redact --note SN-001
    python -m recruitskill.cli prompt --note SN-001
    python -m recruitskill.cli selfcheck
    python -m recruitskill.cli score --note SN-001
    python -m recruitskill.cli eval
    python -m recruitskill.cli eval --skill v2

`selfcheck` needs no API key and no network. It validates the golden set against
the schema and checks that every golden quote is verbatim in its redacted note.
`score` and `eval` call the API unless a cached response already exists.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import evaluate, notes as notes_mod, prompt as prompt_mod, schema
from .llm import DEFAULT_MODEL, LLMClient, MissingApiKey
from .skillfile import REPO_ROOT, SKILL_VERSIONS, load_skill, rubric_dimensions

RESULTS_DIR = REPO_ROOT / "results"


def _load_golden(candidate_id: str, version: str = "v1") -> dict:
    path = notes_mod.golden_dir(version) / f"{candidate_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def cmd_redact(args) -> int:
    note = notes_mod.load_note_by_id(args.note)
    print(note.redacted_body)
    print(f"\n[redaction counts: {note.redaction.counts}]", file=sys.stderr)
    return 0


def cmd_prompt(args) -> int:
    note = notes_mod.load_note_by_id(args.note)
    print(
        prompt_mod.build_prompt(
            note.redacted_body,
            candidate_id=note.note_id,
            role=note.meta.get("role"),
            screen_date=note.meta.get("screen_date"),
            skill=load_skill(args.skill),
        )
    )
    return 0


def cmd_selfcheck(args) -> int:
    """Offline instrument check. No API key, no network, no spend."""
    ok = True
    skill = load_skill(args.skill)
    dims = rubric_dimensions(skill)
    print(f"skill: {skill.name} [{args.skill}]  ({skill.path.relative_to(REPO_ROOT)})")
    print(f"rubric dimensions parsed from SKILL.md: {dims}")

    all_notes = notes_mod.load_all_notes()
    print(f"\nnotes loaded: {len(all_notes)}")
    for note in all_notes:
        leftover = notes_mod.redact(note.redacted_body).had_contact_info
        status = "FAIL" if leftover else "ok"
        if leftover:
            ok = False
        print(
            f"  {note.note_id}  redacted={note.redaction.counts}  "
            f"residual_contact_info={leftover}  [{status}]"
        )

    gdir = notes_mod.golden_dir(args.skill)
    print(f"\ngolden scorecards [{args.skill}]: {notes_mod.golden_ids(gdir)}")
    for cid in notes_mod.golden_ids(gdir):
        golden = _load_golden(cid, args.skill)
        note = notes_mod.load_note_by_id(cid)
        errs = schema.validate_scorecard(golden, skill)
        ground = schema.check_groundedness(golden, note.redacted_body)
        rule = schema.check_recommendation_rule(golden)
        status = "ok" if not (errs or ground or rule) else "FAIL"
        if status == "FAIL":
            ok = False
        print(f"  {cid}: schema={len(errs)} groundedness={len(ground)} rule={len(rule)} [{status}]")
        for e in errs + ground + rule:
            print(f"      {e}")

    print("\nSELFCHECK PASS" if ok else "\nSELFCHECK FAIL")
    return 0 if ok else 1


def _run_one(client: LLMClient, note, offline: bool, skill) -> tuple[str, dict | None, list[str]]:
    p = prompt_mod.build_prompt(
        note.redacted_body,
        candidate_id=note.note_id,
        role=note.meta.get("role"),
        screen_date=note.meta.get("screen_date"),
        skill=skill,
    )
    raw = client.complete(p, offline=offline)
    try:
        card = schema.parse_scorecard(raw)
    except Exception as e:  # noqa: BLE001 - any parse failure is a structure failure
        return raw, None, [f"output did not parse as JSON: {e}"]
    return raw, card, schema.validate_scorecard(card, skill)


def cmd_score(args) -> int:
    note = notes_mod.load_note_by_id(args.note)
    skill = load_skill(args.skill)
    client = LLMClient(model=args.model, usd_cap=args.usd_cap, call_cap=args.call_cap)
    try:
        raw, card, errs = _run_one(client, note, args.offline, skill)
    except MissingApiKey as e:
        print(f"NOT RUN: {e}", file=sys.stderr)
        return 2
    print(json.dumps(card, indent=2) if card else raw)
    if errs:
        print("\nschema errors:", file=sys.stderr)
        for e in errs:
            print(f"  {e}", file=sys.stderr)
    print(f"\nusage: {json.dumps(client.usage_report())}", file=sys.stderr)
    return 0 if not errs else 1


def cmd_eval(args) -> int:
    skill = load_skill(args.skill)
    client = LLMClient(model=args.model, usd_cap=args.usd_cap, call_cap=args.call_cap)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    gdir = notes_mod.golden_dir(args.skill)
    golden_set = notes_mod.golden_ids(gdir)
    records = []
    agreements = []
    ran = 0
    for cid in golden_set:
        note = notes_mod.load_note_by_id(cid)
        golden = _load_golden(cid, args.skill)
        try:
            raw, card, errs = _run_one(client, note, args.offline, skill)
        except MissingApiKey as e:
            print(f"{cid}: NOT RUN ({e})")
            records.append({"candidate_id": cid, "status": "not_run", "reason": str(e)})
            continue
        ran += 1
        ground = schema.check_groundedness(card, note.redacted_body) if card else []
        rule = schema.check_recommendation_rule(card) if card else []
        rec = {
            "candidate_id": cid,
            "status": "ran",
            "bare_json": schema.emitted_bare_json(raw),
            "schema_errors": errs,
            "groundedness_errors": ground,
            "recommendation_rule_errors": rule,
            "scorecard": card,
        }
        if card and not errs:
            ag = evaluate.compare(golden, card)
            agreements.append(ag)
            rec["agreement"] = {
                "recommendation_match": ag.recommendation_match,
                "golden_recommendation": ag.golden_recommendation,
                "got_recommendation": ag.got_recommendation,
                "exact": ag.exact_count,
                "within_one": ag.within_one_count,
                "total": ag.total,
                "per_dimension": [d._asdict() for d in ag.dimensions],
            }
        records.append(rec)
        print(
            f"{cid}: schema_errors={len(errs)} groundedness_errors={len(ground)} "
            f"rule_errors={len(rule)}"
        )

    summary = evaluate.summarize(agreements) if agreements else {"n_cases": 0}
    run_records = [r for r in records if r["status"] == "ran"]
    structure = {
        "cases_run": ran,
        "cases_valid_schema": sum(1 for r in run_records if not r["schema_errors"]),
        "cases_fully_grounded": sum(1 for r in run_records if not r["groundedness_errors"]),
        "cases_following_recommendation_rule": sum(
            1 for r in run_records if not r["recommendation_rule_errors"]
        ),
        "cases_bare_json_no_fence": sum(1 for r in run_records if r["bare_json"]),
        "ungrounded_quote_count": sum(len(r["groundedness_errors"]) for r in run_records),
    }
    usage = client.usage_report()
    out = {
        "model": args.model,
        "skill_version": args.skill,
        "skill_path": str(skill.path.relative_to(REPO_ROOT)),
        "cases_attempted": len(golden_set),
        "cases_run": ran,
        "structure": structure,
        "summary": summary,
        "usage": usage,
        "records": records,
    }
    path = Path(args.out) if args.out else RESULTS_DIR / "eval_latest.json"
    path.write_text(json.dumps(out, indent=2))

    print(f"\ncases run: {ran} of {len(golden_set)}")
    print(f"structure: {json.dumps(structure)}")
    print(f"summary: {json.dumps(summary)}")
    print(f"usage: {json.dumps(usage)}")
    print(f"written: {path}")
    if ran == 0:
        print(
            "\nNOTHING RAN. No API key and no cached responses. "
            "This is the authored-not-run state, not a passing eval."
        )
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="recruitskill")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("redact", help="print a note with contact details removed")
    r.add_argument("--note", required=True)
    r.set_defaults(func=cmd_redact)

    pr = sub.add_parser("prompt", help="print the exact prompt that would be sent")
    pr.add_argument("--note", required=True)
    pr.set_defaults(func=cmd_prompt)

    sc = sub.add_parser("selfcheck", help="offline instrument check, no API key needed")
    sc.set_defaults(func=cmd_selfcheck)

    s = sub.add_parser("score", help="score one note via the API")
    s.add_argument("--note", required=True)
    s.set_defaults(func=cmd_score)

    e = sub.add_parser("eval", help="run the golden set and write a result record")
    e.add_argument("--out")
    e.set_defaults(func=cmd_eval)

    for parser in (r, pr, sc, s, e):
        parser.add_argument(
            "--skill",
            default="v1",
            choices=sorted(SKILL_VERSIONS),
            help="which skill version to run (default v1, the one that produced the committed run)",
        )

    for parser in (s, e):
        parser.add_argument("--model", default=DEFAULT_MODEL)
        parser.add_argument("--usd-cap", type=float, default=1.00, dest="usd_cap")
        parser.add_argument("--call-cap", type=int, default=12, dest="call_cap")
        parser.add_argument("--offline", action="store_true", help="cached responses only")

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
