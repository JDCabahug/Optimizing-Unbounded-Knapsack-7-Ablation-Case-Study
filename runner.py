import json
import sys
import time
import tracemalloc

import core
import data


def main():
    cfg = json.loads(sys.argv[1])
    _, costs, profits = (
        data.load_csv(cfg["data"], cfg["n"]) if cfg["data"] else data.synthetic(cfg["n"], cfg["seed"])
    )
    fn = core.VARIANTS[cfg["variant"]][1]
    W = cfg["W"]
    try:
        if cfg["mode"] == "mem":
            tracemalloc.start()
            res = fn(W, costs, profits)
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            out = {"status": "OK", "peak_kb": peak / 1024}
        else:
            t0 = time.perf_counter()
            res = fn(W, costs, profits)
            out = {"status": "OK", "time_ms": (time.perf_counter() - t0) * 1000}
        out.update(profit=res.profit, states=res.states)
    except MemoryError:
        out = {"status": "OOM"}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
