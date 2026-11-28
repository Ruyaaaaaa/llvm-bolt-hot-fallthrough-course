#!/usr/bin/env python3
"""Compare the same BOLT build with the option disabled and enabled."""

import argparse
import csv
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import re
import shlex
import statistics
import struct
import subprocess
import time


FLAG = "--late-hot-fallthrough"
ROOT = Path(__file__).resolve().parent.parent
PLACEMENTS = re.compile(r"late hot fallthrough in .+?: hot edge count (\d+)")
DYN_UNCONDITIONAL = re.compile(r"(?m)^\s*(\d+)\s*:\s*executed unconditional branches\b")


@dataclass(frozen=True)
class Case:
    name: str
    executable: str
    train: tuple[str, ...] | None
    test: tuple[str, ...]
    symbol: str | None
    reorder: str
    expect_flip: bool | None


def native_command(*args):
    result = subprocess.run([str(x) for x in args], text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=180, env={**os.environ, "LC_ALL": "C"})
    if result.returncode != 0:
        raise RuntimeError(f"{shlex.join([str(x) for x in args])}\n"
                           f"{result.stdout}{result.stderr}")
    return result.stdout


def logged_command(log, *args):
    command = [str(x) for x in args]
    with log.open("w", encoding="utf-8") as out:
        print("$ " + shlex.join(command), file=out, flush=True)
        result = subprocess.run(command, stdout=out, stderr=subprocess.STDOUT,
                                timeout=180, env={**os.environ, "LC_ALL": "C"})
    text = log.read_text(encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"Command failed with exit code {result.returncode}: {log}\n"
                           + "\n".join(text.splitlines()[-12:]))
    return text


def executable_digest(path):
    """Hash the addresses and contents of every executable ELF64 load segment."""
    digest = hashlib.sha256()
    data = path.read_bytes()
    if data[:6] != b"\x7fELF\x02\x01":
        raise ValueError(f"Expected little-endian ELF64: {path}")
    phoff = struct.unpack_from("<Q", data, 32)[0]
    entsize, count = struct.unpack_from("<HH", data, 54)
    executable_segments = 0
    for index in range(count):
        kind, flags, offset, addr, _, filesz, memsz, _ = struct.unpack_from(
            "<IIQQQQQQ", data, phoff + index * entsize
        )
        if kind == 1 and flags & 1:
            digest.update(struct.pack("<QQQ", addr, filesz, memsz))
            digest.update(data[offset:offset + filesz])
            executable_segments += 1
    if not executable_segments:
        raise ValueError(f"No executable segments: {path}")
    return digest.hexdigest()


def correctness_inputs(case):
    if case.executable == "lua":
        return [case.test, (case.test[0], "3", "29"), (case.test[0], "1", "83")]
    mode = case.test[0]
    return [case.test] + [
        (mode, str(n), str(mask), str(seed))
        for n, mask, seed in (
            (1, 0, 8), (1, 127, 3), (13, 5, 7), (128, 127, 0),
            (129, 127, 127), (4321, 1, 17), (4096, 63, 24),
            (31, 2**32 - 1, 2**32 - 33),
        )
    ]


def expected_digest(source, args):
    result = native_command(source, *args).strip()
    if source.name == "branch-driver":
        mode, n, mask, seed = args
        n, mask, seed = map(int, (n, mask, seed))
        tested = n - 1 if mode == "protected" and seed % 2 == 0 else n
        if mask & (mask + 1) == 0:
            period = mask + 1
            cold_values = range((seed // period + 1) * period, seed + tested + 1, period)
            count = len(cold_values)
        else:
            cold_values = [i for i in range(seed + 1, seed + tested + 1) if i & mask == 0]
            count = len(cold_values)
        expected = 3 * n + 4 * count
        if mode == "far":
            a, b = 1, 0
            for _ in range(32):
                a = (a * 1664525) & 0xffffffff
                b = (b * 1664525 + 1013904223) & 0xffffffff
            expected += sum((a * value + b) & 0xffffffff for value in cold_values)
        if result != str(expected & 0xffffffffffffffff):
            raise AssertionError(f"Original kernel failed its independent oracle: {args}")
    return result


def measure(path, args, expected):
    before = time.perf_counter_ns()
    actual = native_command(path, *args).strip()
    elapsed = time.perf_counter_ns() - before
    if actual != expected:
        raise AssertionError(f"Wrong result from {path}: {actual} != {expected}")
    return elapsed


def summarize(samples):
    if not samples:
        return {"pairs": 0}
    paired = [100 * (off / on - 1) for _, off, on in samples]
    rng = random.Random(9421)
    bootstrap = sorted(statistics.median(rng.choices(paired, k=len(paired)))
                       for _ in range(4000))
    return {
        "pairs": len(samples),
        "off_ms_median": statistics.median(off for _, off, _ in samples) / 1e6,
        "on_ms_median": statistics.median(on for _, _, on in samples) / 1e6,
        "paired_speedup_percent": statistics.median(paired),
        "bootstrap_ci95_percent": [bootstrap[100], bootstrap[3899]],
    }


def run_case(ns, case, output):
    directory = output / case.name
    directory.mkdir()
    source = ns.workload_dir / case.executable
    instrumented = directory / "instrumented"
    profile = directory / "training.fdata"
    symbols = [f"--funcs={case.symbol}"] if case.symbol else []
    common = [source, "--no-threads", *symbols]
    data_option = []
    if case.train is not None:
        logged_command(directory / "instrument.log", ns.bolt, *common, "--instrument",
                       f"--instrumentation-file={profile}", "-o", instrumented)
        actual = native_command(instrumented, *case.train).strip()
        if actual != expected_digest(source, case.train):
            raise AssertionError(f"Instrumentation changed output for {case.name}")
        if not profile.is_file() or profile.stat().st_size == 0:
            raise RuntimeError(f"Profiling yielded no data: {case.name}")
        data_option = [f"--data={profile}"]

    outputs = {name: directory / name for name in ("off", "on")}
    optimization_args = [
        *common, *data_option, f"--reorder-blocks={case.reorder}",
        "--reorder-functions=none", "--dyno-stats", "-v=1",
    ]
    stats = {}
    for name, path in outputs.items():
        log = logged_command(directory / f"{name}.log", ns.bolt, *optimization_args,
                             f"{FLAG}={int(name == 'on')}", "-o", path)
        placements = [int(n) for n in PLACEMENTS.findall(log)]
        counts = [int(n) for n in DYN_UNCONDITIONAL.findall(log)]
        stats[name] = {
            "changed_sites": len(placements),
            "profile_count_on_promoted_edges": sum(placements),
            "final_dynamic_unconditional_jumps": counts[-1] if counts else None,
            "elf_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "executable_segments_sha256": executable_digest(path),
        }
        if case.symbol:
            logged_command(directory / f"{name}.disasm.txt", "objdump", "-d",
                           f"--disassemble={case.symbol}", path)
    if stats["off"]["changed_sites"] != 0:
        raise AssertionError("The default path unexpectedly reported a block relocation")
    changed = stats["on"]["changed_sites"] != 0
    same_exec = (stats["off"]["executable_segments_sha256"] ==
                 stats["on"]["executable_segments_sha256"])
    if case.expect_flip is not None and changed != case.expect_flip:
        raise AssertionError(f"Unexpected decision for {case.name}: changed={changed}")
    if case.expect_flip is False and not same_exec:
        raise AssertionError(f"Executable bytes changed for ineligible workload {case.name}")
    if case.expect_flip is True and same_exec:
        raise AssertionError(f"No emitted code change for eligible workload {case.name}")
    off_count = stats["off"]["final_dynamic_unconditional_jumps"]
    on_count = stats["on"]["final_dynamic_unconditional_jumps"]
    removed = off_count - on_count if off_count is not None and on_count is not None else None
    if case.expect_flip is True and (removed is None or removed <= 0):
        raise AssertionError(f"No dynamic jump reduction in {case.name}")

    checks = correctness_inputs(case)
    expected = expected_digest(source, case.test)
    for args in checks:
        reference = expected if args == case.test else expected_digest(source, args)
        for path in outputs.values():
            if native_command(path, *args).strip() != reference:
                raise AssertionError(f"Correctness check failed for {path} {args}")

    rng = random.Random(1201)
    first = ["off", "on"] * (ns.pairs // 2) + (["off"] if ns.pairs % 2 else [])
    rng.shuffle(first)
    timings = []
    if first:
        for path in outputs.values():
            measure(path, case.test, expected)
        for name in first:
            order = [name, "on" if name == "off" else "off"]
            times = {mode: measure(outputs[mode], case.test, expected) for mode in order}
            timings.append((name, times["off"], times["on"]))
        with (directory / "timings.csv").open("w", encoding="utf-8", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(["pair", "first", "off_ns", "on_ns"])
            for index, row in enumerate(timings, 1):
                writer.writerow((index, *row))

    report = {
        "name": case.name,
        "train": case.train,
        "test": case.test,
        "reorder_blocks": case.reorder,
        "equal_executable_segments": same_exec,
        "equal_elf": stats["off"]["elf_sha256"] == stats["on"]["elf_sha256"],
        "correctness_inputs": len(checks),
        "expected_output": expected,
        "off": stats["off"],
        "on": stats["on"],
        "estimated_dynamic_jumps_removed": removed,
        **summarize(timings),
    }
    print(json.dumps(report, ensure_ascii=False), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bolt", type=Path, default=Path("/opt/bolt/bin/llvm-bolt"))
    parser.add_argument("--workload-dir", type=Path, default=ROOT / "bin")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pairs", type=int, default=21)
    parser.add_argument("--iterations", type=int, default=180_000_000)
    parser.add_argument("--lua-rounds", type=int, default=260)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--cases", nargs="+",
                        choices=("biased", "far-cold", "balanced", "fallthrough",
                                 "protected", "small-profile", "no-profile",
                                 "ext-tsp-control", "lua-sort"))
    ns = parser.parse_args()
    ns.bolt = ns.bolt.resolve()
    ns.workload_dir = ns.workload_dir.resolve()
    if ns.pairs < 0 or not 1 <= ns.iterations <= 2**32 - 128 or ns.lua_rounds < 1:
        parser.error("Provide nonnegative pair count and positive workload sizes")
    cpus = os.sched_getaffinity(0)
    cpu = min(cpus) if ns.cpu is None else ns.cpu
    if cpu not in cpus:
        parser.error(f"CPU {cpu} is outside process affinity {sorted(cpus)}")
    os.sched_setaffinity(0, {cpu})
    output = ns.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    n = str(ns.iterations)
    lua = str(ROOT / "workloads" / "table-sort.lua")
    cases = [
        Case("biased", "branch-driver", ("branch", "4194304", "127", "0"),
             ("branch", n, "127", "37"), "branch_kernel", "none", True),
        Case("far-cold", "branch-driver", ("far", "4194304", "1023", "0"),
             ("far", n, "1023", "37"), "far_branch_kernel", "none", True),
        Case("balanced", "branch-driver", ("branch", "4194304", "1", "0"),
             ("branch", n, "1", "37"), "branch_kernel", "none", False),
        Case("fallthrough", "branch-driver", ("fall", "4194304", "127", "0"),
             ("fall", n, "127", "37"), "fallthrough_kernel", "none", False),
        Case("protected", "branch-driver", ("protected", "4194304", "127", "0"),
             ("protected", n, "127", "37"), "protected_kernel", "none", False),
        Case("small-profile", "branch-driver", ("branch", "512", "127", "0"),
             ("branch", n, "127", "37"), "branch_kernel", "none", False),
        Case("no-profile", "branch-driver", None,
             ("branch", n, "127", "37"), "branch_kernel", "none", False),
        Case("ext-tsp-control", "branch-driver", ("branch", "4194304", "127", "0"),
             ("branch", n, "127", "37"), "branch_kernel", "ext-tsp", False),
        Case("lua-sort", "lua", (lua, "80", "51"),
             (lua, str(ns.lua_rounds), "73"), None, "ext-tsp", None),
    ]
    version = native_command(ns.bolt, "--version").strip()
    result = {
        "tool": version,
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "cpu": cpu,
        "perf_pmu": Path("/sys/bus/event_source/devices/cpu").exists(),
        "cases": [],
    }
    print(version, flush=True)
    for case in cases:
        if ns.cases is None or case.name in ns.cases:
            result["cases"].append(run_case(ns, case, output))
    (output / "summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
