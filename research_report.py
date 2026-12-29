"""Regenerate the held-out results report and plot from saved benchmark JSON."""
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev


def average(values):
    defined = [value for value in values if value is not None]
    return mean(defined) if defined else None


def fmt(value, digits=3):
    return "N/A" if value is None else f"{value:.{digits}f}"


def summarize(paths):
    groups = defaultdict(list)
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        config = data["config"]
        budget = config["budget_bytes"]
        expected = {(workload, seed, method[0]) for workload in config["workloads"]
                    for seed in config["seeds"] for method in config["methods"]}
        observed = {(run["workload"], run["seed"], run["method"]) for run in data["runs"]}
        assert expected == observed and len(data["runs"]) == len(expected)
        for run in data["runs"]:
            windows = run["windows"]
            assert len(windows) == (20 if run["workload"] == "pilot" else 4)
            assert all(w["events"] == 10000 for w in windows)
            if run["method"] != "exact":
                assert all(w["state_peak_bytes"] <= budget and w["snapshot_peak_bytes"] <= budget
                           for w in windows)
            certified = run["method"].startswith("certified")
            if certified:
                assert all(w["certificate_samples"] == 100 for w in windows)
            groups[budget // 1024, run["workload"], run["method"]].append({
                "f1": average(w["threshold_f1"] for w in windows),
                "top10": mean(w["precision_at_10"] for w in windows),
                "state": mean(w["state_average_bytes"] for w in windows) / 1024,
                "peak": max((w["snapshot_peak_bytes"] or w["state_peak_bytes"]) for w in windows) / 1024,
                "rate": sum(w["events"] for w in windows) * 1e9 / sum(w["update_ns"] for w in windows),
                "snapshot_ms": sum(w["snapshot_ns"] for w in windows) / (len(windows) * 100 * 1e6),
                "decision_us": average(w["decision"]["elapsed_ns"] / 1000 for w in windows if w["decision"]),
                "complete": sum(w["complete"] for w in windows) if certified else None,
                "exact_set": sum(w["exact_set"] for w in windows) if certified else None,
                "certified_samples": sum(w["certificate_complete"] for w in windows) if certified else None,
                "samples": sum(w["certificate_samples"] for w in windows) if certified else None,
                "heap": sum(w["unseen_heap"] < 100 for w in windows) if certified else None,
                "raw": sum(w["unseen_raw"] < 100 for w in windows) if certified else None,
                "windows": len(windows),
            })
    rows = []
    for (budget, workload, method), seeds in sorted(groups.items()):
        top = [seed["top10"] for seed in seeds]
        f1 = [seed["f1"] for seed in seeds if seed["f1"] is not None]
        row = {"budget": budget, "workload": workload, "method": method,
               "top10_sd": stdev(top) if len(top) > 1 else None,
               "f1_sd": stdev(f1) if len(f1) > 1 else None,
               "peak": max(seed["peak"] for seed in seeds)}
        for field in ("f1", "top10", "state", "rate", "snapshot_ms", "decision_us"):
            row[field] = average(seed[field] for seed in seeds)
        for field in ("complete", "exact_set", "certified_samples", "samples", "heap", "raw", "windows"):
            row[field] = sum(seed[field] for seed in seeds) if seeds[0][field] is not None else None
        rows.append(row)
    return rows


def main():
    import altair as alt

    paths = sorted(Path("results").glob("uncertainty-heldout-*k.json"))
    assert paths, "Run the held-out benchmarks first"
    rows = summarize(paths)
    values = [row for row in rows if row["method"] != "exact"]
    chart = alt.Chart(alt.Data(values=values)).mark_point(filled=True, size=65, opacity=0.8).encode(
        x=alt.X("state:Q", title="Mean detector state (KiB)", scale=alt.Scale(zero=False)),
        y=alt.Y("top10:Q", title="Mean top-10 precision", scale=alt.Scale(domain=[0, 1])),
        color="method:N", shape=alt.Shape("budget:N", title="Budget (KiB)"),
        tooltip=["method:N", "workload:N", "budget:Q", "state:Q", "peak:Q", "top10:Q", "top10_sd:Q", "f1:Q",
                 "f1_sd:Q", "rate:Q", "snapshot_ms:Q", "complete:Q", "windows:Q"],
    ).properties(width=250, height=180).facet(
        facet=alt.Facet("workload:N", title=None), columns=2
    ).resolve_scale(x="independent").properties(title="Accuracy and detector memory across held-out seeds")
    chart.save("docs/uncertainty-memory-accuracy.html")
    budgets = sorted({row["budget"] for row in rows})
    lines = ["# Held-out research results", "",
             "Each mean averages the seed-level means. SD is the sample standard deviation across seeds. "
             "Threshold F1 is undefined when both true and estimated sets are empty. Peak memory includes "
             "sampled snapshot and scratch for approximate methods. Exact counting is the unbounded oracle.",
             "", "[Interactive accuracy and memory plot](uncertainty-memory-accuracy.html)", ""]
    for budget in budgets:
        lines += [f"## {budget} KiB allowance", "",
                  "|Workload|Method|Threshold F1|Top-10 precision (SD)|State KiB|Sampled peak KiB|Coverage at window end|",
                  "|---|---|---:|---:|---:|---:|---:|"]
        for row in rows:
            if row["budget"] != budget:
                continue
            coverage = "N/A" if row["complete"] is None else f'{row["complete"]}/{row["windows"]}'
            lines.append(f'|{row["workload"]}|{row["method"]}|{fmt(row["f1"])}|'
                         f'{fmt(row["top10"])} ({fmt(row["top10_sd"])})|{fmt(row["state"],1)}|'
                         f'{fmt(row["peak"],1)}|{coverage}|')
        lines += [""]
    lines += ["## Certificate ablation and cost", "",
              "|Budget KiB|Workload|Fixed certified heap/raw/residual final windows|Joint exact-set windows|"
              "Joint coverage at all snapshots|Joint update/s|Joint snapshot ms|Joint decision µs|",
              "|---:|---|---|---|---|---:|---:|---:|"]
    for row in rows:
        if row["method"] != "certified-joint":
            continue
        fixed = next(r for r in rows if r["budget"] == row["budget"] and r["workload"] == row["workload"]
                     and r["method"] == "certified-fixed")
        lines.append(f'|{row["budget"]}|{row["workload"]}|{fixed["heap"]}/{fixed["raw"]}/{fixed["complete"]}'
                     f' of {fixed["windows"]}|{row["exact_set"]}/{row["windows"]}|'
                     f'{row["certified_samples"]}/{row["samples"]}|{fmt(row["rate"],0)}|'
                     f'{fmt(row["snapshot_ms"])}|{fmt(row["decision_us"],1)}|')
    Path("docs/uncertainty-results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Summarized {len(paths)} exports and {len(rows)} method/workload/budget combinations.")


if __name__ == "__main__":
    main()
