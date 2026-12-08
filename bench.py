"""Benchmark harness for the 7-variant ablation study.

Each measurement runs in its own child process (runner.py) with the address
space capped at --cap-mb (default 500 MB, RLIMIT_AS) and a wall-clock timeout,
so an out-of-memory failure shows up as a result ("OOM") instead of a crash.
Time and memory are measured in separate runs because tracemalloc slows code down.

Examples:
    python bench.py --items 30 --budgets 2000 5000 100000 --repeats 3
    python bench.py --data items.csv --items 10 30 100 --budgets 2000 10000 100000 1000000
    python bench.py --variants 2 7 --items 30 --budgets 1000000 --timeout 600

Writes results.csv (one row per variant, item count and budget) and prints a table.
"""

import argparse
import csv
import json
import os
import platform
import statistics
import subprocess
import sys

import core

try:
    import resource            # Linux and macOS
except ImportError:
    resource = None            # Windows: the cap is applied with a job object instead

HERE = os.path.dirname(os.path.abspath(__file__))
RUNNER = os.path.join(HERE, "runner.py")
BRUTE_FORCE_MAX_W = 60
CAP_WARNING = []               # filled once if the RAM cap could not be applied


def _windows_job_with_cap(cap_bytes):
    """Create a Windows job object that limits each process in it to cap_bytes of
    committed memory. Returns the job handle, or None if it could not be set up."""
    import ctypes

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class BASIC(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", ctypes.c_uint32), ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t), ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32)]

    class EXTENDED(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BASIC), ("IoInfo", IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    JobObjectExtendedLimitInformation = 9

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = ctypes.c_void_p
    k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    k32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    k32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]

    job = k32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = EXTENDED()
    info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_PROCESS_MEMORY | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    info.ProcessMemoryLimit = cap_bytes
    ok = k32.SetInformationJobObject(job, JobObjectExtendedLimitInformation,
                                     ctypes.byref(info), ctypes.sizeof(info))
    if not ok:
        k32.CloseHandle(job)
        return None
    return job, k32


def run_once(variant, n, W, mode, data, seed, cap_mb, timeout):
    payload = json.dumps(dict(variant=variant, n=n, W=W, mode=mode, data=data, seed=seed))
    cap = cap_mb * 1024 * 1024
    kwargs = {}
    if resource is not None:
        kwargs["preexec_fn"] = lambda: resource.setrlimit(resource.RLIMIT_AS, (cap, cap))

    job = None
    if resource is None and os.name == "nt":
        try:
            job = _windows_job_with_cap(cap)
        except Exception:
            job = None
        if job is None and not CAP_WARNING:
            CAP_WARNING.append("WARNING: could not apply the RAM cap on this system, so no OOM results are possible.")
            print(CAP_WARNING[0])

    p = subprocess.Popen([sys.executable, RUNNER, payload], stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, cwd=HERE, **kwargs)
    try:
        if job is not None:
            handle, k32 = job
            if not k32.AssignProcessToJobObject(handle, int(p._handle)):
                if not CAP_WARNING:
                    CAP_WARNING.append("WARNING: could not attach the RAM cap to the test process, so no OOM results are possible.")
                    print(CAP_WARNING[0])
        try:
            out, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
            return {"status": "TIMEOUT"}
    finally:
        if job is not None:
            job[1].CloseHandle(job[0])

    lines = out.strip().splitlines()
    if p.returncode == 0 and lines:
        return json.loads(lines[-1])
    return {"status": "OOM" if "MemoryError" in err else "ERROR", "detail": err[-300:]}


def measure(variant, n, W, args):
    if variant == 1 and (W > BRUTE_FORCE_MAX_W or n > 6):
        return {"status": "SKIPPED"}
    times = []
    first = None
    for _ in range(args.repeats):
        r = run_once(variant, n, W, "time", args.data, args.seed, args.cap_mb, args.timeout)
        if r["status"] != "OK":
            return r                      # OOM / TIMEOUT / ERROR: no point repeating
        first = first or r
        times.append(r["time_ms"])
    mem = run_once(variant, n, W, "mem", args.data, args.seed, args.cap_mb, args.timeout)
    if mem["status"] != "OK":
        return mem
    return {"status": "OK", "time_ms": statistics.mean(times), "peak_kb": mem["peak_kb"],
            "states": first["states"], "profit": first["profit"]}


def machine_info():
    """CPU, core count, Python and OS, written into every row of results.csv so results
    from different computers can be told apart. Reads names only, no effect on timing."""
    cpu = ""
    try:
        if sys.platform.startswith("win"):
            import winreg
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0]
        elif sys.platform == "darwin":
            cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                                 capture_output=True, text=True).stdout.strip()
        else:
            with open("/proc/cpuinfo", encoding="utf-8") as f:
                cpu = next((line.split(":", 1)[1].strip() for line in f if line.startswith("model name")), "")
    except Exception:
        pass
    return {
        "cpu": " ".join((cpu or platform.processor() or "unknown").split()),
        "cores": os.cpu_count() or "",
        "python": platform.python_version(),
        "os": f"{platform.system()} {platform.release()}",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--items", type=int, nargs="+", default=[30], help="item counts n")
    ap.add_argument("--budgets", type=int, nargs="+", default=[2000, 5000, 100000], help="budgets W in pesos")
    ap.add_argument("--variants", type=int, nargs="+", default=[2, 3, 4, 5, 6, 7, 8])
    ap.add_argument("--repeats", type=int, default=3, help="timing runs to average")
    ap.add_argument("--cap-mb", type=int, default=500, help="RAM cap per run (RLIMIT_AS)")
    ap.add_argument("--timeout", type=int, default=300, help="seconds per run")
    ap.add_argument("--data", default=None, help="CSV with name,wholesale_cost,tingi_profit (default: synthetic)")
    ap.add_argument("--seed", type=int, default=0, help="seed for synthetic data")
    ap.add_argument("--out", default="results.csv")
    args = ap.parse_args()
    if args.data is not None:
        args.data = os.path.abspath(args.data)

    if args.data is None:
        print("NOTE: using SYNTHETIC items, not real Davao prices. Pass --data items.csv for the real study.\n")

    info = machine_info()
    info.update(cap_mb=args.cap_mb, repeats=args.repeats,
                data=os.path.basename(args.data) if args.data else "synthetic")
    print(f"Machine: {info['cpu']} | {info['cores']} cores | Python {info['python']} | {info['os']}\n")

    rows = []
    for n in args.items:
        for W in args.budgets:
            batch = []
            for v in args.variants:
                r = measure(v, n, W, args)
                batch.append({"variant": v, "name": core.VARIANTS[v][0], "n": n, "W": W, **r, **info})
            ref = next((b["profit"] for b in batch if b["variant"] in (2, 3) and b["status"] == "OK"), None)
            for b in batch:
                b["profit_match"] = "" if ref is None or b["status"] != "OK" else b["profit"] == ref
            rows.extend(batch)

    fields = ["variant", "name", "n", "W", "status", "time_ms", "peak_kb", "states", "profit", "profit_match",
              "cpu", "cores", "python", "os", "cap_mb", "repeats", "data"]
    with open(os.path.join(HERE, args.out), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    print(f"{'#':>2} {'variant':<24}{'n':>4}{'W':>10}  {'status':<8}{'time ms':>12}{'peak KB':>11}{'states':>13}{'profit':>11}  match")
    for r in rows:
        ok = r["status"] == "OK"
        print(f"{r['variant']:>2} {r['name']:<24}{r['n']:>4}{r['W']:>10}  {r['status']:<8}"
              f"{(format(r['time_ms'], '.3f') if ok else '-'):>12}"
              f"{(format(r['peak_kb'], '.0f') if ok else '-'):>11}"
              f"{(r['states'] if ok else '-'):>13}{(r['profit'] if ok else '-'):>11}  {r['profit_match']}")
    print(f"\nSaved {args.out}. Profit matching compares each variant with the 2D DP (or 1D DP if 2D failed).")
    print("Pure greedy (variant 6) is expected to mismatch on some instances.")


if __name__ == "__main__":
    main()