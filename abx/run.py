"""Start the whole local environment: the exchange, five institutional services and
the filing API with its portal, each in its own process.

    python3 -m abx.run              # seed if needed, then start everything
    python3 -m abx.run --reseed     # rebuild the synthetic records first

To serve it publicly (a hosting service, or a server), set ABX_HOST=0.0.0.0. Only the
portal and filing API listen there; the exchange and the agencies stay on 127.0.0.1.
The port is ABX_PORT, else PORT (which most hosting services set), else 8000.

The demo clock is fixed at 2026-12-08 unless ABX_TODAY is set, so the seeded
scenarios (renewals due, a dissolved business, an expired license) always hold.
"""
import argparse
import os
import signal
import subprocess
import sys
import time

import httpx

DEFAULT_TODAY = "2026-12-08"

PROCESSES = [
    ("exchange", "abx.router:app", 8100),
    ("sos", "abx.services.sos:app", 8101),
    ("dor", "abx.services.dor:app", 8102),
    ("city", "abx.services.city:app", 8103),
    ("county", "abx.services.county:app", 8104),
    ("authority", "abx.services.authority:app", 8105),
    ("gateway", "abx.gateway:app", int(os.environ.get("ABX_PORT") or os.environ.get("PORT") or "8000")),
]


def start(env=None, quiet=False):
    env = {**os.environ, **(env or {})}
    env.setdefault("ABX_TODAY", DEFAULT_TODAY)
    procs = []
    processes = [(n, t, int(env.get("ABX_PORT") or env.get("PORT") or p) if n == "gateway" else p) for n, t, p in PROCESSES]
    for name, target, port in processes:
        host = env.get("ABX_HOST", "127.0.0.1") if name == "gateway" else "127.0.0.1"
        cmd = [sys.executable, "-m", "uvicorn", target, "--host", host, "--port", str(port),
               "--log-level", "warning" if quiet else "info"]
        procs.append((name, subprocess.Popen(cmd, env=env)))
    for name, target, port in processes:
        for _ in range(100):
            try:
                httpx.get(f"http://127.0.0.1:{port}/openapi.json", timeout=1)
                break
            except httpx.HTTPError:
                time.sleep(0.1)
        else:
            stop(procs)
            raise RuntimeError(f"{name} did not start on port {port}")
    return procs


def stop(procs):
    for _, p in procs:
        p.send_signal(signal.SIGINT)
    for _, p in procs:
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            p.kill()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reseed", action="store_true", help="rebuild the synthetic records")
    args = parser.parse_args()
    os.environ.setdefault("ABX_TODAY", DEFAULT_TODAY)
    from .common import DATA
    if args.reseed or not (DATA / "seed.json").exists():
        subprocess.run([sys.executable, "-m", "abx.seed"], check=True)
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt))   # hosts stop with SIGTERM
    procs = start()
    print(f"\nAbsaroka Business Exchange is running (demo date {os.environ['ABX_TODAY']}).")
    port = PROCESSES[-1][2]
    print(f"  Portal and filing API   http://127.0.0.1:{port}")
    print(f"  API reference           http://127.0.0.1:{port}/docs")
    print("  Exchange (router)       http://127.0.0.1:8100/listClients")
    print("Press Ctrl-C to stop.\n")
    try:
        while all(p.poll() is None for _, p in procs):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop(procs)


if __name__ == "__main__":
    main()
