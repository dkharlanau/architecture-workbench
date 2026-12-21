"""Repeat WB-106 in an isolated Mac tool directory. Never overwrite the inputs."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess as sp
import sys
from tempfile import mkdtemp
from datetime import datetime

LAB = Path(__file__).resolve().parent
ROOT = LAB.parents[1]
KIT = ROOT / ".workbench/model-kit"
sys.path.insert(0, str(ROOT/"tools"))
from import_review import PACK, review
from workshop import library, render, ranked, backlog


def run(*args, **kwargs):
    return sp.run(args, cwd=KIT, check=True, **kwargs)


def download(name, url, digest):
    file = KIT/name
    if not file.exists():
        temp = KIT/(name+".part")
        run("curl", "-fLsS", "--retry", "3", "-o", temp, url)
        temp.replace(file)
    with file.open("rb") as stream:
        check = hashlib.sha256()
        for block in iter(lambda: stream.read(1048576), b""):
            check.update(block)
    if check.hexdigest() != digest:
        sys.exit(f"Checksum mismatch. Remove {file} and retry.")
    return file


def setup():
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        sys.exit("This launcher targets Apple silicon. See the manual steps in labs/model-import/README.md.")
    if not shutil.which("npm") or not shutil.which("node"):
        sys.exit("Install Node.js and npm before running the import lab.")
    KIT.mkdir(parents=True, exist_ok=True)
    java = "jdk-21.0.13.1+2/Contents/Home"
    home = ROOT/".workbench/sensor-kit"/java
    if not (home/"bin/java").exists():
        home = KIT/java
        if not (home/"bin/java").exists():
            tar = download("jdk.tgz", "https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jdk_aarch64_mac_hotspot_21.0.13.1_2.tar.gz",
                           "48067f2b7c958ed104a9d8a5749be7d25220b0a356b4d2d1bcfaab3e16ad0b14")
            run("tar", "-xf", tar)
    os.environ.update(JAVA_HOME=str(home), PATH=str(home/"bin")+":"+os.environ["PATH"])
    if not (KIT/"cli/structurizr.sh").exists():
        cli = download("cli.zip", "https://github.com/structurizr/cli/releases/download/v2025.11.09/structurizr-cli.zip",
                       "f5365a463fc44d539ed19bec00c48ba1e1ecda0ccfd1ba40d2e7472d264eb79a")
        run("unzip", "-oq", cli, "-d", "cli")
    if not (KIT/"Archi.app").exists():
        dmg = download("archi.dmg", "https://github.com/archimatetool/archi.io/releases/download/5_12_1/Archi-Mac-Silicon-5.12.1.dmg",
                       "6b2872afbdda9208c0709ab7ca7cb8bf4c9a76ddea5fa7612b6ed29485021c8f")
        mount = KIT/"volume"
        run("hdiutil", "attach", "-readonly", "-nobrowse", "-mountpoint", mount, dmg)
        try:
            run("ditto", mount/"Archi.app", KIT/"Archi.app")
        finally:
            run("hdiutil", "detach", mount)
    for name in ("package.json", "package-lock.json", "bpmn.cjs"):
        shutil.copy(LAB/name, KIT/name)
    run("npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    setup()
    out = Path(mkdtemp(prefix=datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=KIT))
    print("Writing fresh imports to", out, flush=True)
    with (out/"structurizr.log").open("w") as log:
        run("bash","cli/structurizr.sh","export","-workspace",PACK/"workspace.dsl",
            "-format","json","-output",out, stdout=log, stderr=sp.STDOUT)
    with (out/"bpmn.json").open("w") as log:
        run("node","bpmn.cjs",PACK/"order-to-cash.bpmn",out,stdout=log)
    with (out/"archi.log").open("w") as log:
        run("Archi.app/Contents/MacOS/Archi","-application","com.archimatetool.commandline.app",
            "-consoleLog","-nosplash","-data",out/"data","--xmlexchange.import",PACK/"order-to-cash.archimate.xml",
            "--saveModel",out/"orders.archimate","--xmlexchange.export",out/"export.xml",
            "--html.createReport",out/"report", stdout=log,stderr=sp.STDOUT)
    for file in (out/"report/model-otc/images").glob("*.png"):
        shutil.copy(file,out)
    results = review(out)
    print("Verified",results["c4"]["explicit"],"explicit C4 links,",results["bpmn"]["flows"],
          "BPMN flows and",results["archi"]["relationships"],"ArchiMate relationships.")
    _, blocks, cases = library()
    render(blocks,cases,ranked(backlog()),out,imports=out)
    page = out/"models.html"
    shutil.copy(page, ROOT/".workbench/my-models.html")
    print("Report",page)
    if not args.no_open:
        run("open",page)


if __name__ == "__main__":
    main()
