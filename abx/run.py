"""Start the whole local environment: the exchange, five institutional services and
the filing API with its portal, each in its own process.

    python3 -m abx.run              # seed if needed, then start everything
    python3 -m abx.run --reseed     # rebuild the synthetic records first
    python3 -m abx.run --one-process  # every service in one Python process (hosted demos)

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


def serve_one_process(env=None):
    """Run every service in one Python process, each on its own port.

    Seven separate interpreters use about 435 MB, which small hosting plans can't hold.
    One interpreter serving all seven apps uses a fraction of that. The services still
    talk to each other over HTTP through the exchange, exactly as they do in separate
    processes, so behavior is the same.
    """
    import asyncio
    import importlib
    import anyio.to_thread
    import uvicorn

    env = {**os.environ, **(env or {})}
    resolved = [(n, t, int(env.get("ABX_PORT") or env.get("PORT") or p) if n == "gateway" else p) for n, t, p in PROCESSES]

    async def serve():
        # Sync endpoints run in a thread pool, and one request can hop through several services.
        anyio.to_thread.current_default_thread_limiter().total_tokens = 120
        servers = []
        for name, target, port in resolved:
            module, attr = target.split(":")
            app = getattr(importlib.import_module(module), attr)
            host = env.get("ABX_HOST", "127.0.0.1") if name == "gateway" else "127.0.0.1"
            config = uvicorn.Config(app, host=host, port=port, log_level="info" if name == "gateway" else "warning")
            servers.append(uvicorn.Server(config))
        await asyncio.gather(*(s.serve() for s in servers))

    asyncio.run(serve())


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
    parser.add_argument("--one-process", action="store_true",
                        help="serve every service from one Python process (also ABX_ONE_PROCESS=1)")
    args = parser.parse_args()
    os.environ.setdefault("ABX_TODAY", DEFAULT_TODAY)
    from .common import DATA
    if args.reseed or not (DATA / "seed.json").exists():
        subprocess.run([sys.executable, "-m", "abx.seed"], check=True)
    if args.one_process or os.environ.get("ABX_ONE_PROCESS") == "1":
        port = int(os.environ.get("ABX_PORT") or os.environ.get("PORT") or "8000")
        print(f"\nAbsaroka Business Exchange is starting in one process on port {port} (demo date {os.environ['ABX_TODAY']}).\n")
        serve_one_process()
        return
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
