#!/usr/bin/env python3
"""Run the FIFO boundary bench and the slice loopbacks on the default RTL and on the
opt-in registered-full variant rtl/variants/rx_cdc_fifo_wreg.v (issue #477).

    uvx --from cocotb==2.1.0 python verification/rx_cdc_fifo_bench.py [--work DIR]

Needs iverilog on PATH. Builds in a scratch directory and writes nothing into the
repo. Exit 0 iff every test passes on both configurations and they report the same
depth, latencies and word counts.
"""
import argparse
import json
import os
import pathlib
import sys
import tempfile
import xml.etree.ElementTree as ET

from cocotb_tools.runner import get_runner

HERE = pathlib.Path(__file__).resolve().parent
RTL = HERE.parent / "rtl"
CONFIGS = {"default": RTL / "rx_cdc_fifo.v", "wreg": RTL / "variants" / "rx_cdc_fifo_wreg.v"}
OTHER = ["slice.v", "lane_tx_ser.v", "lane_rx_des.v", "rx_cdc_empty_flag.v", "slice_accept.v"]


def run(build, sources, top, module, params, env):
    runner = get_runner("icarus")
    runner.build(sources=sources, hdl_toplevel=top, parameters=params, build_dir=build,
                 always=True, timescale=("1ns", "1ps"))
    results = runner.test(hdl_toplevel=top, test_module=module, build_dir=build,
                          test_dir=build, extra_env=env)
    cases = ET.parse(results).getroot().findall(".//testcase")
    failed = [c.get("name") for c in cases if c.find("failure") is not None]
    return len(cases), failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=pathlib.Path)
    args = ap.parse_args()
    work = (args.work or pathlib.Path(tempfile.mkdtemp(prefix="fifo-bench-"))).resolve()
    seed = os.environ.get("SEED", "20261023")
    os.environ["PYTHONPATH"] = str(HERE)
    sys.path.insert(0, str(HERE))
    summaries, bad = {}, []
    for config, fifo in CONFIGS.items():
        summary = work / f"{config}.json"
        summary.unlink(missing_ok=True)
        total, failed = run(work / f"fifo-{config}", [fifo, RTL / "rx_cdc_empty_flag.v"], "rx_cdc_fifo",
                            "test_rx_cdc_fifo", {"W": 16},
                            {"CONFIG": config, "SEED": seed, "SUMMARY_PATH": str(summary)})
        print(f"RESULT {config} fifo: {total - len(failed)}/{total} passed {failed}")
        bad += failed or ([] if total else ["no tests ran"])
        summaries[config] = json.loads(summary.read_text())
        print(f"RESULT {config} fifo summary: {json.dumps(summaries[config], sort_keys=True)}")
        for lanes in (16, 8):
            total, failed = run(work / f"slice-{config}-{lanes}", [fifo] + [RTL / n for n in OTHER],
                                "slice", "test_slice", {"N": lanes},
                                {"LANES": str(lanes), "SEED": seed,
                                 "SUMMARY_PATH": str(work / f"slice-{config}-{lanes}.json")})
            print(f"RESULT {config} slice N={lanes}: {total - len(failed)}/{total} passed {failed}")
            bad += failed or ([] if total else ["no tests ran"])
    strip = [{k: v for k, v in s.items() if k != "config"} for s in summaries.values()]
    if strip[0] != strip[1]:
        bad.append("the two configurations report different figures")
    print("RESULT", "FAIL" if bad else "PASS", bad or "")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
