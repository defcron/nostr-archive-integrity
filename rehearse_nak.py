"""Rehearse a synthetic archive restore through two local nak relays."""

from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep


CHECK = Path(__file__).resolve().with_name("archive-check.py")
TEST_KEY = "1".zfill(64)  # Public fixture key. Use only on loopback.


def run(*command, data=None, expected=0):
    stdin = {"stdin": subprocess.DEVNULL} if data is None else {"input": data}
    result = subprocess.run(command, capture_output=True, timeout=15, **stdin)
    if result.returncode != expected:
        raise RuntimeError(f"{Path(command[0]).name} exited {result.returncode}: "
                           f"{result.stderr.decode(errors='replace').strip()}")
    return result.stdout


@contextmanager
def relay(nak, directory, *options):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    command = [nak, "serve", "--hostname", "127.0.0.1", "--port", str(port), *options]
    server = subprocess.Popen(command, cwd=directory, stdout=subprocess.DEVNULL)
    try:
        deadline = monotonic() + 5
        while monotonic() < deadline and server.poll() is None:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    break
            except OSError:
                sleep(0.05)
        else:
            raise RuntimeError("The loopback relay did not start.")
        yield f"ws://127.0.0.1:{port}"
    finally:
        if server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


def event_ids(payload):
    return sorted(json.loads(line)["id"] for line in payload.splitlines() if line.strip())


def main():
    nak = shutil.which("nak")
    if not nak:
        raise RuntimeError("Install nak v0.22.3 and make it available on PATH.")
    with TemporaryDirectory() as workspace:
        root = Path(workspace)
        seed = root / "seed.jsonl"
        source, candidate, receipt = (root / name for name in ("source.jsonl", "copy.jsonl", "receipt.json"))
        events = [run(nak, "event", "--sec", TEST_KEY, "-k", "1", "--ts", str(1767225600 + i),
                      "-c", f"Synthetic restore event {i}") for i in range(2)]
        seed.write_bytes(b"".join(events))
        with relay(nak, root, "--events", str(seed)) as url:
            source.write_bytes(run(nak, "req", "-k", "1", url))
        expected_ids = event_ids(seed.read_bytes())
        if len(set(expected_ids)) != 2 or event_ids(source.read_bytes()) != expected_ids:
            raise RuntimeError("The source export did not contain the two seeded events.")

        run(sys.executable, str(CHECK), "seal", str(source), str(receipt))
        candidate.write_bytes(source.read_bytes().splitlines(keepends=True)[0])
        run(sys.executable, str(CHECK), "verify", str(candidate), str(receipt), expected=1)
        candidate.write_bytes(source.read_bytes())
        run(sys.executable, str(CHECK), "verify", str(candidate), str(receipt))
        with relay(nak, root) as url:
            run(nak, "event", url, data=candidate.read_bytes())
            restored = run(nak, "req", "-k", "1", url)
        if event_ids(restored) != expected_ids:
            raise RuntimeError("Restored events did not match the seeded IDs.")
        print("Verified two restored event IDs and rejected an archive missing one event.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError, KeyError) as error:
        sys.exit(str(error))
