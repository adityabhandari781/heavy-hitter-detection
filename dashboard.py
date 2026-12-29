"""Local live replay of the bounded detector."""
import json
from collections import deque
from dataclasses import asdict
from io import BytesIO, TextIOWrapper
from uuid import uuid4

import streamlit as st

from detector import BUDGET, CertifiedDetector, ComparisonDetector, Detector, reports
from experiment import calibrate, calibrate_certified
from kafka_replay import subscribe
from workload import RESEARCH_WORKLOADS, Ingestion, generate, ip, read_csv


@st.cache_data
def feasible_capacities():
    return calibrate(BUDGET)


@st.cache_data
def certified_configurations():
    return calibrate_certified(BUDGET)


def source(upload, seed, workload):
    if upload is None:
        yield from generate(seed, workload=workload)
    else:
        with TextIOWrapper(BytesIO(upload), encoding="utf-8-sig", newline="") as records:
            yield from read_csv(records)


def rows(items, events):
    return [{"Source IP": ip(key), "Estimated requests": count, "Share (%)": round(100 * count / events, 2)}
            for key, count in items]


st.set_page_config(page_title="Adaptive Heavy Hitter", page_icon=":material/monitoring:", layout="wide")
st.title("Adaptive Heavy Hitter")
st.caption("Estimate the most frequent source IPs in each 10,000-request window.")

calibration, feasible = feasible_capacities()
with st.sidebar:
    st.header("Replay settings")
    kafka = st.checkbox("Use Kafka input")
    upload = st.file_uploader("Replay CSV", type="csv", disabled=kafka,
                              help="Leave empty to generate a synthetic stream.")
    workload = st.selectbox("Synthetic workload", RESEARCH_WORKLOADS, disabled=kafka or upload is not None)
    seed = st.number_input("Seed", min_value=0, value=42, step=1, disabled=kafka or upload is not None)
    mode = st.selectbox("Detector", ("Adaptive hybrid", "Fixed hybrid", "Fixed Space Saving", "Compare adaptive detectors"))
    capacity = st.selectbox("Candidate capacity", feasible, index=feasible.index(64),
                            disabled=mode in ("Adaptive hybrid", "Compare adaptive detectors"))
    interval = st.number_input("Requests per refresh", min_value=100, max_value=10_000,
                               value=1000, step=100)
    if st.button("Start replay", type="primary"):
        try:
            consumer, records = subscribe() if kafka else (None, None)
        except ImportError:
            st.error("Install the Kafka client using the README command.")
        except ValueError as exc:
            st.error(str(exc))
        else:
            previous = st.session_state.get("replay")
            if previous is not None and previous["running"]:
                previous["reports"].close()
                if previous.get("consumer") is not None:
                    previous["consumer"].close()
            ingestion = Ingestion()
            if records is None:
                records = source(upload.getvalue() if upload is not None else None, seed, workload)
            detector = Detector(capacity, hybrid=mode != "Fixed Space Saving",
                                adaptive=mode in ("Adaptive hybrid", "Compare adaptive detectors"), feasible=feasible)
            configs = None
            if mode == "Compare adaptive detectors":
                configs = certified_configurations()
                detector = ComparisonDetector(detector, CertifiedDetector(configurations=configs, policy="joint"))
            st.session_state.replay = {
                "reports": reports(ingestion.accept(records), detector, interval=int(interval)),
                "ingestion": ingestion, "snapshot": None, "history": deque(maxlen=100),
                "run_id": uuid4().hex[:8], "running": True, "failure": None, "consumer": consumer,
                "configs": configs,
            }

    replay = st.session_state.get("replay")
    if replay is not None and replay["running"]:
        if st.button("Stop replay"):
            replay["reports"].close()
            if replay.get("consumer") is not None:
                replay["consumer"].close()
            replay["running"] = False


@st.fragment(run_every=0.5 if replay is not None and replay["running"] else None)
def monitor():
    if replay is None:
        st.info("Start a replay to see the ranked estimates and capacity decisions.")
        return

    if replay["running"]:
        try:
            snapshot = next(replay["reports"])
            if snapshot is not None:
                replay["snapshot"] = snapshot
            if snapshot is not None and snapshot.final:
                replay["history"].append({
                    "Window": snapshot.window_id, "Capacity": snapshot.capacity,
                    "Replacement rate (%)": round(100 * snapshot.replacements / snapshot.events, 2),
                    "Updates / second": round(snapshot.events * 1e9 / max(snapshot.update_ns, 1)),
                    "Next capacity": snapshot.decision.next_capacity if snapshot.decision else None,
                    "Decision": snapshot.decision.reason if snapshot.decision else (
                        "fixed capacity" if snapshot.events == 10_000 else "partial window"),
                })
                if snapshot.comparison:
                    other = snapshot.comparison
                    replay["history"][-1].update({
                        "Proposed capacity": other.capacity, "Proposed sketch width": other.width,
                        "Proposed updates / second": round(other.events * 1e9 / max(other.update_ns, 1)),
                        "Coverage certified": other.complete, "Exact set certified": other.exact_set,
                        "Proposed decision": other.decision.reason if other.decision else "partial window",
                    })
        except (StopIteration, UnicodeError, ValueError) as exc:
            replay["running"] = False
            if replay.get("consumer") is not None:
                replay["consumer"].close()
            if not isinstance(exc, StopIteration):
                replay["failure"] = str(exc)
            st.rerun()

    if replay["failure"]:
        st.error(replay["failure"])
    snapshot = replay["snapshot"]
    rejected = replay["ingestion"].rejected
    st.caption(f"Run {replay['run_id']} · {'Replaying' if replay['running'] else 'Replay ended'}"
               f" · {rejected:,} rejected records")
    if snapshot is None:
        if replay["running"] and replay.get("consumer") is not None:
            st.info("Kafka is ready. Start the publisher in PowerShell.")
        elif not replay["failure"]:
            st.warning("The replay contained no accepted requests.")
        return

    window, requests, slots, rate = st.columns(4)
    window.metric("Window", snapshot.window_id)
    requests.metric("Accepted in window", f"{snapshot.events:,}")
    slots.metric("Candidate capacity", snapshot.capacity)
    rate.metric("Updates / second", f"{snapshot.events * 1e9 / max(snapshot.update_ns, 1):,.0f}")

    if snapshot.comparison:
        other = snapshot.comparison
        left, right = st.columns(2)
        with left:
            st.subheader("Replacement-rate adaptive")
            st.caption(f"{snapshot.capacity} candidates · {snapshot.width} sketch width")
            st.metric("Calibrated update-state peak", f"{max(calibration['hybrid'][snapshot.capacity].values()) / 1024:.1f} KiB")
            st.dataframe(rows(snapshot.top, snapshot.events), hide_index=True)
            with st.expander(f"Estimated threshold heavy hitters ({len(snapshot.threshold)})"):
                if snapshot.threshold:
                    st.dataframe(rows(snapshot.threshold, snapshot.events), hide_index=True)
            if snapshot.decision:
                st.caption(f"{snapshot.decision.reason} · next {snapshot.decision.next_capacity} slots")
        with right:
            st.subheader("Uncertainty-guided adaptive")
            st.caption(f"{other.capacity} candidates · {other.width} sketch width")
            st.metric("Updates / second", f"{other.events * 1e9 / max(other.update_ns, 1):,.0f}")
            st.metric("Calibrated peak detector memory", f"{replay['configs'][other.capacity, other.width] / 1024:.1f} KiB")
            threshold = (other.events + 99) // 100
            st.caption(f"Untracked upper bound {other.unseen_residual} · threshold {threshold}")
            st.write(f"Candidate coverage {'certified' if other.complete else 'uncertain'} · "
                     f"exact set {'certified' if other.exact_set else 'uncertain'}")
            st.write(f"{len(other.confirmed)} confirmed · {len(other.possible)} possible")
            st.dataframe([{"Source IP": ip(key), "Lower": lo, "Upper": hi}
                          for key, lo, hi in other.bounds[:10]], hide_index=True)
            with st.expander("Threshold candidates"):
                st.dataframe([{"Source IP": ip(key), "Lower": lo, "Upper": hi,
                               "Status": "Confirmed" if lo >= threshold else "Possible"}
                              for key, lo, hi in other.bounds if hi >= threshold], hide_index=True)
            if other.decision:
                st.caption(f"{other.decision.reason} · next {other.decision.next_capacity} slots, "
                           f"width {other.decision.next_width}")
        history = list(replay["history"])
        if history:
            completed = st.expander("Completed windows", key="completed_windows", on_change="rerun")
            if completed.open:
                with completed:
                    st.line_chart(history, x="Window", y=["Capacity", "Proposed capacity"])
                    st.dataframe(history, hide_index=True)
        if not replay["running"]:
            export = {"run_id": replay["run_id"], "rejected_events": rejected, **asdict(snapshot)}
            export["comparison"].update(complete=other.complete, exact_set=other.exact_set,
                                        confirmed=other.confirmed, possible=other.possible)
            st.download_button("Download latest snapshot", data=json.dumps(export, indent=2),
                               file_name="comparison.json", mime="application/json")
        return

    st.subheader("Estimated top 10")
    top = rows(snapshot.top, snapshot.events)
    st.bar_chart(top, x="Source IP", y="Estimated requests", sort=False, horizontal=True,
                 alt="Estimated request counts for the ten most frequent source IPs")
    st.dataframe(top, hide_index=True)

    with st.expander(f"Estimated threshold heavy hitters ({len(snapshot.threshold)})"):
        if snapshot.threshold:
            st.dataframe(rows(snapshot.threshold, snapshot.events), hide_index=True)
        else:
            st.caption("No estimated shares reached 1% in this window.")
    if replay["history"]:
        completed = st.expander("Completed windows", key="completed_windows", on_change="rerun")
        if completed.open:
            with completed:
                history = list(replay["history"])
                capacity_plot, throughput_plot = st.columns(2)
                with capacity_plot:
                    st.line_chart(history, x="Window", y="Capacity", alt="Candidate capacity by window")
                with throughput_plot:
                    st.line_chart(history, x="Window", y="Updates / second", alt="Update throughput by window")
                st.dataframe(history, hide_index=True)

    if not replay["running"]:
        st.download_button("Download latest snapshot", data=json.dumps(
            {"run_id": replay["run_id"], "rejected_events": rejected, **asdict(snapshot)}, indent=2),
            file_name="snapshot.json", mime="application/json")


monitor()
