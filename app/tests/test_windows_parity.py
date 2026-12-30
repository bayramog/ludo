"""Check the Windows port inventory without installing an emulator or fetching Git history."""
import ast
import csv
import re
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "windows"
ENGINE = ROOT / "engine" / "romm_sync_engine"


def table(name, key):
    with (DOCS / name).open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    assert rows
    for line, row in enumerate(rows, 2):
        assert None not in row and all(row.values()), (name, line, row)
    indexed = {r[key]: r for r in rows}
    assert len(indexed) == len(rows), f"duplicate {key} in {name}"
    return indexed


@pytest.fixture(scope="module")
def core():
    return ast.parse((ENGINE / "sync_core.py").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def routes():
    return table("parity.tsv", "route")


def test_scope_matches_the_two_fork_comparisons_and_side_branch():
    rows = table("source-map.tsv", "path")
    plan = (DOCS / "README.md").read_text(encoding="utf-8")
    groups = re.findall(r"^\| ([A-Z]+) \| ", plan, re.MULTILINE)
    assert len(groups) == len(set(groups))
    assert set(groups) == {r["group"] for r in rows.values()}

    def changed(column):
        return {path for path, r in rows.items() if r[column] != "-"}

    pr, fork, upstream, other = map(changed, ["pr254", "fork", "upstream", "adapters"])
    assert set(rows) == pr | fork | other
    assert (len(pr), len(fork), len(other)) == (597, 589, 17)
    assert len(fork & upstream) == 59
    assert (len(pr - fork), len(fork - pr)) == (11, 3)
    assert len({path.casefold() for path in rows}) == len(rows)
    for path, row in rows.items():
        assert (row["same_as_dev"] == "yes") == (row["group"] == "EQ"), path
    assert {p for p in rows if rows[p]["group"] == "SPLIT"} == {
        "app/ludo_app/backend.py", "engine/romm_sync_engine/sync_core.py",
    }


def test_core_candidates_keep_their_platform_and_route(core, routes):
    """Include both match tables. The installed .info index is tested separately on device."""
    rows = table("cores.tsv", "core")
    mappings = {}
    names = {"platform_core_map": "exact_names", "_PLATFORM_KEYWORD_CORES": "keywords"}
    for node in ast.walk(core):
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            name = getattr(target, "attr", None) or getattr(target, "id", None)
            if name in names and isinstance(node.value, ast.Dict):
                assert name not in mappings
                mappings[name] = ast.literal_eval(node.value)
    assert set(mappings) == set(names)
    for name, mapping in mappings.items():
        expected = {(k, c) for k, choices in mapping.items() for c in choices}
        actual = {(k, c) for c, r in rows.items()
                  for k in r[names[name]].split("|") if k != "-"}
        assert actual == expected, f"Refresh cores.tsv for {name}"
    for r in rows.values():
        assert set(r["routes"].split(",")) <= routes.keys(), r
        assert (r["exact_names"], r["keywords"]) != ("-", "-")


def test_standalone_and_bundle_routes_have_a_windows_review(core, routes):
    specs = next(n.value for n in core.body if isinstance(n, ast.Assign)
                 and any(getattr(t, "id", None) == "STANDALONE_EMULATORS" for t in n.targets))
    def spec_key(key):
        if isinstance(key, ast.Attribute) and key.attr == "KEY" and isinstance(key.value, ast.Name):
            tree = ast.parse((ENGINE / f"{key.value.id}.py").read_text(encoding="utf-8"))
            return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                        and any(getattr(t, "id", None) == key.attr for t in n.targets))
        return ast.literal_eval(key)

    assert {spec_key(k) for k in specs.keys} <= routes.keys()
    for module in ("pcsx2_standalone", "rpcs3_standalone", "dolphin_standalone"):
        tree = ast.parse((ENGINE / f"{module}.py").read_text(encoding="utf-8"))
        keys = {ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                and isinstance(n.value, ast.Constant)
                and any(getattr(t, "id", "").endswith("KEY") for t in n.targets)}
        assert keys and keys <= routes.keys()
    for module in ENGINE.glob("retrodeck_*.py"):
        route = module.stem.removeprefix("retrodeck_") + "-rd"
        assert routes[route]["linux_host"] == "RetroDECK"
    assert routes["armsx2"]["linux_host"] == "ARM only"
    assert routes["hakux-lr"]["linux_host"] == "Linux KVM"
    assert routes["ppsspp-external"]["launch"] == "external"


def test_each_route_has_live_source_anchors_and_existing_regression_tests(core, routes):
    symbols = {n.name for n in ast.walk(core) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    for key, row in routes.items():
        assert row["source"] in symbols, key
        for name in row["tests"].split(","):
            files = [ROOT / p / "tests" / f"test_{name}.py" for p in ("app", "engine")]
            assert sum(p.is_file() for p in files) == 1, (key, name)
        for column in ("linux_play", "windows_play"):
            evidence = row[column]
            assert evidence == "open" or (
                evidence.startswith("evidence/") and ".." not in Path(evidence).parts
                and (DOCS / evidence).is_file()
            ), (key, column)
