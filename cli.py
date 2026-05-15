"""D4 DPS Calculator CLI

Usage:
    python cli.py calc --input fixtures/sample.yaml
    python cli.py calc --input build.yaml --json
    python cli.py serve --port 8000
"""
import json
import sys
from pathlib import Path

import typer
import yaml

from damage_engine import calculate
from damage_engine.classes import get_class
from damage_engine.d2core_importer import extract_bd_id, fetch_build, import_from_d2core
from damage_engine.normalize import build_request
from damage_engine.types import DamageResult

app = typer.Typer(add_completion=False, no_args_is_help=True)


def _load_request(input_path: Path):
    if not input_path.exists():
        typer.echo(f"error: {input_path} not found", err=True)
        raise typer.Exit(2)
    data = yaml.safe_load(input_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        typer.echo("error: yaml root must be a mapping", err=True)
        raise typer.Exit(2)

    op = data.get("overpower") or {}
    return build_request(
        class_meta=get_class(data["class"]),
        main_stat=float(data.get("main_stat", 0)),
        weapon_min=float(data["weapon"]["min"]),
        weapon_max=float(data["weapon"]["max"]),
        skill_name=str(data["skill"]["name"]),
        skill_percent_pct=float(data["skill"]["percent"]),
        hits_per_second=float(data["skill"]["hits_per_second"]),
        skill_kind=str(data["skill"].get("kind", "direct")),
        affixes_raw=list(data.get("affixes") or []),
        globals_raw=list(data.get("globals") or []),
        crit_chance_pct=float(data.get("crit_chance", 0)),
        vulnerable_uptime_pct=float(data.get("vulnerable_uptime", 0)),
        overpower_chance_pct=float(data.get("overpower_chance", 0)),
        op_current_life_pct=float(op.get("current_life_pct", 100)),
        op_max_life=float(op.get("max_life", 0)),
        op_base_life=float(op.get("base_life", 0)),
        op_current_fortify=float(op.get("current_fortify", 0)),
        attack_speed_multiplier=float(data.get("attack_speed_multiplier", 1.0)),
    )


def _result_to_dict(r: DamageResult) -> dict:
    return {
        "dps": r.dps,
        "expected_hit": r.expected_hit,
        "base_damage": r.base_damage,
        "main_stat_multiplier": r.main_stat_multiplier,
        "branches": [
            {
                "crit": b.crit, "vulnerable": b.vulnerable, "overpower": b.overpower,
                "probability": b.probability,
                "additive_total": b.additive_total,
                "global_product": b.global_product,
                "per_hit_damage": b.per_hit_damage,
                "weighted_damage": b.weighted_damage,
            }
            for b in r.branches
        ],
    }


def _print_pretty(r: DamageResult, req) -> None:
    typer.echo(f"\n=== {req.skill.name} | {req.class_meta.name.value} ===")
    typer.echo(f"DPS:           {r.dps:>15,.1f}")
    typer.echo(f"E[per hit]:    {r.expected_hit:>15,.1f}")
    typer.echo(f"Base damage:   {r.base_damage:>15,.1f}")
    typer.echo(f"MainStat mult: {r.main_stat_multiplier:>15.4f}")
    typer.echo("\nBranch breakdown:")
    typer.echo(f"  {'Crit':>5} {'Vuln':>5} {'OP':>5} {'P':>8} {'Add':>10} {'GlobMul':>10} {'PerHit':>14} {'Weighted':>14}")
    for b in r.branches:
        typer.echo(
            f"  {str(b.crit):>5} {str(b.vulnerable):>5} {str(b.overpower):>5} "
            f"{b.probability:>8.4f} {b.additive_total:>10.4f} {b.global_product:>10.4f} "
            f"{b.per_hit_damage:>14,.1f} {b.weighted_damage:>14,.1f}"
        )


@app.command()
def calc(
    input: Path = typer.Option(..., "--input", "-i", help="Build YAML file"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON instead of pretty"),
):
    """Compute DPS for a build defined in YAML."""
    try:
        req = _load_request(input)
        result = calculate(req)
    except (ValueError, KeyError, TypeError, yaml.YAMLError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(2)
    if json_out:
        typer.echo(json.dumps(_result_to_dict(result), indent=2))
    else:
        _print_pretty(result, req)


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(8000, "--port", "-p"),
):
    """Launch the FastAPI web app."""
    import uvicorn
    uvicorn.run("web.app:app", host=host, port=port, reload=False)


@app.command()
def import_build(
    url: str = typer.Option(..., "--url", "-u", help="d2core build URL or bd ID"),
    output: Path | None = typer.Option(None, "--output", "-o", help="Save intermediate YAML"),
    calc_after: bool = typer.Option(False, "--calc", help="Run DPS calculation after import"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON instead of pretty"),
    variant: int = typer.Option(0, "--variant", "-v", help="Build variant index (0-based)"),
):
    """Import a build from d2core.com and optionally calculate DPS."""
    try:
        bd_id = extract_bd_id(url)
    except ValueError as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(2)

    typer.echo(f"Fetching build {bd_id}...")
    build = fetch_build(bd_id)
    variants = build.get("variants", [])
    if len(variants) > 1:
        typer.echo(f"  {len(variants)} variants:")
        for i, v in enumerate(variants):
            marker = " ←" if i == variant else ""
            typer.echo(f"    [{i}] {v.get('name', f'变体 {i+1}')}{marker}")
    result = import_from_d2core(bd_id, variant_index=variant)

    # Print warnings
    for w in result.warnings:
        prefix = {"critical": "CRIT", "warning": "WARN", "info": "INFO"}.get(w.severity, "    ")
        typer.echo(f"  [{prefix}] {w.field}: {w.message}", err=(w.severity == "critical"))

    if result.damage_request is None:
        typer.echo("error: Could not produce DamageRequest (see CRIT warnings above)", err=True)
        raise typer.Exit(2)

    if json_out:
        typer.echo(json.dumps(result.intermediate_dict, ensure_ascii=False, indent=2))
    else:
        typer.echo(f"\nBuild: {result.intermediate_dict['_meta']['build_title']}")
        typer.echo(f"Class: {result.intermediate_dict['_meta']['char']} (S{result.intermediate_dict['_meta']['season']})")
        typer.echo(f"Variant: {result.intermediate_dict['_meta']['variant_name']}")
        typer.echo(f"  main_stat:  {result.intermediate_dict['main_stat']:.0f}")
        typer.echo(f"  weapon:     {result.intermediate_dict['weapon']['min']}-{result.intermediate_dict['weapon']['max']}")
        typer.echo(f"  skill:      {result.intermediate_dict['skill']['name']} ({result.intermediate_dict['skill']['percent']}%)")
        typer.echo(f"  affixes:    {len(result.intermediate_dict['affixes'])} entries")
        typer.echo(f"  globals:    {len(result.intermediate_dict['globals'])} entries")
        typer.echo(f"  crit:       {result.intermediate_dict['crit_chance']}%")
        typer.echo(f"  vuln uptime:{result.intermediate_dict['vulnerable_uptime']}%")
        typer.echo(f"  OP chance:  {result.intermediate_dict['overpower_chance']}%")

    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(yaml.dump(result.intermediate_dict, allow_unicode=True, sort_keys=False), encoding="utf-8")
        typer.echo(f"Saved intermediate YAML to {output}")

    if calc_after and result.damage_request:
        dps_result = calculate(result.damage_request)
        if json_out:
            typer.echo(json.dumps(_result_to_dict(dps_result), indent=2))
        else:
            _print_pretty(dps_result, result.damage_request)


if __name__ == "__main__":
    app()
