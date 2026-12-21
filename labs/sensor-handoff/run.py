"""Install and run an isolated sensor workshop on Apple silicon."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import signal
import socket
import subprocess as sp
import sys
import time

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
KIT = ROOT / ".workbench/sensor-kit"
K = KIT / "kafka_2.13-4.1.1"
H = KIT / "hivemq-ce-2026.6"
J = KIT / "jdk-21.0.13.1+2/Contents/Home"
PYTHON = KIT / "venv/bin/python"
ARCHIVES = [
    ("jdk.tgz", "https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jdk_aarch64_mac_hotspot_21.0.13.1_2.tar.gz",
     "48067f2b7c958ed104a9d8a5749be7d25220b0a356b4d2d1bcfaab3e16ad0b14", J / "bin/java"),
    ("kafka.tgz", "https://archive.apache.org/dist/kafka/4.1.1/kafka_2.13-4.1.1.tgz",
     "791e8ee6996982d8055829367a80391f94c1bca7329b2fbb658bfc211a77472e", K / "bin/kafka-storage.sh"),
    ("hive.zip", "https://github.com/hivemq/hivemq-community-edition/releases/download/2026.6/hivemq-ce-2026.6.zip",
     "ad5c85e7395c716a3a35dee13e00a25e916e21868c400e3713f3d7877157a206", H / "bin/run.sh"),
]


def archive(item):
    filename, url, digest, target = item
    if target.exists():
        return
    file = KIT / filename
    if not file.exists():
        temp = file.with_suffix(".part")
        sp.run(["curl", "-fLsS", "--retry", "3", "-o", temp, url], check=True)
        temp.replace(file)
    check = hashlib.sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            check.update(block)
    if check.hexdigest() != digest:
        raise RuntimeError(f"Checksum mismatch. Remove {file} and try again.")
    sp.run(["tar", "-xf", file], cwd=KIT, check=True)


def rabbit():
    # Unpack Homebrew bottles without registering a system service.
    if not (KIT / "rabbit-ready").exists():
        sp.run(["brew", "fetch", "erlang", "rabbitmq"], check=True)
        for name in ("erlang", "rabbitmq"):
            file = sp.check_output(["brew", "--cache", name], text=True).strip()
            sp.run(["tar", "-xf", file], cwd=KIT, check=True)
        erl, = (KIT / "erlang").glob("*/lib/erlang/bin/erl")
        server, = (KIT / "rabbitmq").glob("*/sbin/rabbitmq-server")
        (KIT / "opt").mkdir(exist_ok=True)
        link = KIT / "opt/erlang"
        if not link.exists():
            link.symlink_to(erl.parents[3])
        for file in [erl, server.parent / "rabbitmq-env", server.parent / "rabbitmq-defaults"]:
            file.chmod(0o755)
            file.write_text(file.read_text().replace("@@HOMEBREW_CELLAR@@", str(KIT))
                            .replace("@@HOMEBREW_PREFIX@@", str(KIT)))
        crypto, = (KIT / "erlang").glob("*/lib/erlang/lib/crypto-*/priv/lib/crypto.so")
        for line in sp.check_output(["otool", "-L", crypto], text=True).splitlines():
            if "@@HOMEBREW_PREFIX@@" in line:
                old = line.strip().split()[0]
                new = old.replace("@@HOMEBREW_PREFIX@@", "/opt/homebrew")
                if not Path(new).exists():
                    raise RuntimeError(f"Install the Homebrew OpenSSL dependency for {new}")
                crypto.chmod(0o755)
                sp.run(["install_name_tool", "-change", old, new, crypto], check=True)
                sp.run(["codesign", "-fs", "-", crypto], check=True)
        (KIT / "rabbit-ready").touch()
    server, = (KIT / "rabbitmq").glob("*/sbin/rabbitmq-server")
    return server


def install():
    if not PYTHON.exists():
        sp.run(["uv", "venv", "--python", "3.12", KIT / "venv"], check=True)
    sp.run(["uv", "pip", "install", "--python", PYTHON, "-r", LAB / "requirements.txt"], check=True)
    with ThreadPoolExecutor(4) as pool:
        server = pool.submit(rabbit)
        list(pool.map(archive, ARCHIVES))
    shutil.copy(LAB / "config/hivemq.xml", H / "conf/config.xml")
    return server.result()


def check_ports():
    for port in (21883, 29092, 29093, 25672, 35672, 24369):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
            except OSError as exc:
                raise RuntimeError(f"Port {port} is busy. Leave existing services alone and retry later.") from exc


def run(folder, server):
    check_ports()
    env = dict(os.environ, JAVA_HOME=str(J), PATH=f"{J}/bin:{KIT}/opt/erlang/bin:"+os.environ["PATH"],
               HIVEMQ_JMX_ENABLED="false", JAVA_OPTS="-Xmx384m -XX:ActiveProcessorCount=4",
               KAFKA_HEAP_OPTS="-Xmx512M -XX:ActiveProcessorCount=4")
    rb = dict(env, HOME=str(folder), ERL_EPMD_PORT="24369", ERL_EPMD_ADDRESS="127.0.0.1",
              RABBITMQ_NODE_IP_ADDRESS="127.0.0.1", RABBITMQ_NODE_PORT="25672", RABBITMQ_DIST_PORT="35672",
              RABBITMQ_NODENAME="wb105@localhost", RABBITMQ_CONFIG_FILE=str(LAB / "config/rabbitmq.conf"),
              RABBITMQ_MNESIA_BASE=str(folder/"db"), RABBITMQ_LOG_BASE=str(folder/"log"),
              RABBITMQ_ENABLED_PLUGINS_FILE=str(folder/"enabled_plugins"),
              RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS="+S 4:4 -kernel inet_dist_use_interface {127,0,0,1}")
    config = LAB / "config/kafka.properties"
    storage = K / "bin/kafka-storage.sh"
    uid = sp.check_output([storage, "random-uuid"], env=env, cwd=folder, text=True).strip()
    sp.run([storage, "format", "--standalone", "-t", uid, "-c", config], check=True, cwd=folder, env=env)
    jobs = {}
    try:
        for name, cmd, settings, ready in [
            ("kafka", [K/"bin/kafka-server-start.sh", config], env, "Kafka Server started"),
            ("hivemq", ["bash", H/"bin/run.sh"], env, "Started HiveMQ in"),
            ("rabbitmq", [server], rb, "completed with")]:
            log = folder / (name+".log")
            with log.open("w") as out:
                jobs[name] = (sp.Popen(cmd, stdout=out, stderr=sp.STDOUT, env=settings,
                                       cwd=folder, start_new_session=True), log, ready)
        deadline = time.monotonic()+90
        for proc, log, ready in jobs.values():
            while ready not in log.read_text(errors="replace"):
                if proc.poll() is not None or time.monotonic()>deadline:
                    raise RuntimeError(f"Startup failed. Read {log}")
                time.sleep(.4)
        print("2/3  Brokers ready. Sending evt-42 and testing recovery.", flush=True)
        print("Kafka cleanup may take up to 65 seconds. Watch for the earliest offset to change.", flush=True)

        def probe(name):
            args = [LAB/"bridge.py"] if name=="bridge" else [
                LAB/"probe.py", name, "--server-version",
                {"kafka":"4.1.1", "hivemq":"2026.6", "rabbitmq":server.parents[1].name}[name]]
            with (folder/(name+".err")).open("w") as err:
                report = sp.check_output([PYTHON, *args], stderr=err, timeout=150, cwd=folder)
            result = json.loads(report)
            (folder/(name+".json")).write_bytes(report)
            print(f"  {name} passed {len(result['cases'])} cases", flush=True)
            return name, result

        with ThreadPoolExecutor(4) as pool:
            return dict(pool.map(probe, ["kafka","hivemq","rabbitmq","bridge"]))
    finally:
        for proc, *_ in jobs.values():
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
        for proc, *_ in jobs.values():
            try:
                proc.wait(timeout=15)
            except sp.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        if "rabbitmq" in jobs:
            sp.run([KIT/"opt/erlang/bin/epmd", "-kill"], env=rb, stdout=sp.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    if (platform.system(),platform.machine()) != ("Darwin","arm64") or not all(shutil.which(x) for x in ("brew","uv")):
        sys.exit("Use Apple silicon macOS with Homebrew and uv. See labs/sensor-handoff/README.md.")
    KIT.mkdir(exist_ok=True, parents=True)
    with (KIT/"lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        folder = KIT / datetime.now().strftime("%Y%m%d-%H%M%S")
        folder.mkdir(mode=0o700)
        print("1/3  Preparing the local lab. Logs and results in", folder, flush=True)
        reports = run(folder, install())
        sys.path.insert(0, str(ROOT/"tools"))
        from workshop import library, render, ranked, backlog
        _, blocks, cases = library()
        render(blocks, cases, ranked(backlog()), folder, recordings=reports, run_id=folder.name)
        page = folder/"sensors.html"
        latest = ROOT/".workbench/my-sensors.html"
        shutil.copy(page, latest.with_suffix(".part"))
        latest.with_suffix(".part").replace(latest)
        print("3/3  Brokers stopped. Open", page)
        if not args.no_open:
            sp.run(["open", page], check=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    main()
