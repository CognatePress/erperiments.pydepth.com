"""What open() picks with no encoding=, and what decoding costs, per interpreter.

PEP 686 makes UTF-8 mode the default in 3.15. This runs every interpreter given
on the command line (the one running the script first) in a child process, once
under the locale the shell has and once under a real, non-UTF-8 locale, and
prints:

  1. the interpreter's utf8_mode flag, locale.getencoding() and open().encoding,
  2. two one-line files read with no encoding= under the Latin-1 locale: one
     written as UTF-8, one as Latin-1,
  3. read throughput of a 16 MB ASCII file and a 16 MB file with non-ASCII
     characters on every line, in binary and as four codecs.

The Latin-1 locale has to exist on the machine. It is not simulated: the C
locale is coerced to UTF-8 by CPython, which would make every interpreter look
alike, so when no Latin-1 locale can be set the locale rows are skipped and the
script says so rather than falling back.

It prints no interpreter banner. The first line names the platform and the
Latin-1 locale, and the version of each interpreter is the first column of every
table (ADR-023).

Run:
    python3 experiments/evalloop/encoding.py [interpreter ...]
"""

import locale
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LATIN1_CANDIDATES = ["en_US.ISO8859-1", "en_US.ISO-8859-1", "en_US.iso88591"]
TEXT = "café naïve"
FILE_BYTES = 16_000_000
REPEAT = 5
CODECS = ["binary", "utf-8", "latin-1", "ascii"]


def available_latin1_locale() -> str | None:
    saved = locale.setlocale(locale.LC_CTYPE)
    try:
        for name in LATIN1_CANDIDATES:
            try:
                locale.setlocale(locale.LC_CTYPE, name)
            except locale.Error:
                continue
            return name
        return None
    finally:
        locale.setlocale(locale.LC_CTYPE, saved)


# ---- child modes: run by each interpreter under test -------------------------------------------


def child_info(path: str) -> None:
    get = getattr(locale, "getencoding", None) or (lambda: locale.getpreferredencoding(False))
    langinfo = getattr(locale, "nl_langinfo", None)  # absent on Windows, where getencoding() is the answer
    observed = langinfo(locale.CODESET) if langinfo else get()
    with open(path) as handle:
        opened = handle.encoding
    print(sys.version.split()[0], sys.flags.utf8_mode, get(), opened, observed)


def child_read(path: str) -> None:
    with open(path) as handle:
        encoding = handle.encoding
        try:
            text = handle.read()
        except UnicodeDecodeError as exc:
            print(sys.version.split()[0], encoding, "raised", exc)
            return
    print(sys.version.split()[0], encoding, "ok", ascii(text.rstrip("\n")))


def child_throughput(path: str) -> None:
    size = os.path.getsize(path)
    cells = []
    for codec in CODECS:
        best = float("inf")
        for _ in range(REPEAT):
            start = time.perf_counter()
            if codec == "binary":
                with open(path, "rb") as handle:
                    handle.read()
            else:
                with open(path, encoding=codec, errors="replace") as handle:
                    handle.read()
            best = min(best, time.perf_counter() - start)
        cells.append(size / best / 1e6)
    print(sys.version.split()[0], *cells)


# ---- parent ------------------------------------------------------------------------------------


def run_child(python: str, mode: str, path: Path, lc_all: str | None) -> list[str]:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
    if lc_all is not None:
        env["LC_ALL"] = lc_all
    proc = subprocess.run(
        [python, os.path.abspath(__file__), "--child", mode, str(path)],
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    if mode == "read":
        return proc.stdout.strip().split(" ", 3)
    return proc.stdout.split()


def hex_groups(data: bytes) -> str:
    return data.hex(" ", 4)[:23] + "..."


def write_files(root: Path) -> None:
    (root / "probe.txt").write_text("probe", encoding="ascii")
    (root / "utf8.txt").write_bytes((TEXT + "\n").encode("utf-8"))
    (root / "latin1.txt").write_bytes((TEXT + "\n").encode("latin-1"))
    ascii_line = "the quick brown fox jumps over the lazy dog 0123456789\n"
    mixed_line = "the quick brown fox, café naïve résumé, jumps over the lazy dog\n"
    for name, line in (("ascii.txt", ascii_line), ("mixed.txt", mixed_line)):
        encoded = line.encode("utf-8")
        (root / name).write_bytes(encoded * (FILE_BYTES // len(encoded)))


def main() -> None:
    interpreters = [sys.executable] + sys.argv[1:]
    latin1 = available_latin1_locale()
    print(f"platform {sys.platform}, Latin-1 locale {latin1 or 'not available (the locale rows are skipped)'}\n")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_files(root)

        print("what open() picks\n")
        print(f"{'python':<10}{'locale':<20}{'utf8_mode':>10}{'locale.getencoding':>21}{'open().encoding':>18}")
        for python in interpreters:
            for lc_all in [None] + ([latin1] if latin1 else []):
                version, utf8_mode, getenc, opened, observed = run_child(python, "info", root / "probe.txt", lc_all)
                label = latin1 if lc_all else f"{observed} (this shell)"  # the shell's codeset, as the child sees it
                print(f"{version:<10}{label:<20}{utf8_mode:>10}{getenc:>21}{opened:>18}")

        if latin1:
            print(f"\nthe same two files, opened with no encoding= under {latin1}")
            for name, codec in (("utf8.txt", "utf-8"), ("latin1.txt", "latin-1")):
                raw = (root / name).read_bytes()
                print(f"\n  {name} is {hex_groups(raw)}")
                for python in interpreters:
                    version, opened, outcome, detail = run_child(python, "read", root / name, latin1)
                    print(f"    {version:<10}{opened:<12}{outcome:<8}{detail}")

        print(f"\nread throughput, MB/s, {FILE_BYTES // 1_000_000} MB file, best of {REPEAT}\n")
        print(f"{'python':<10}{'file':<13}" + "".join(f"{c:>{6 if c == 'binary' else 9}}" for c in CODECS))
        for python in interpreters:
            for name in ("ascii.txt", "mixed.txt"):
                version, *cells = run_child(python, "throughput", root / name, None)
                print(f"{version:<10}{name:<13}" + "".join(f"{float(c):>{6 if i == 0 else 9}.0f}" for i, c in enumerate(cells)))

    print(
        "\nevery decode uses errors='replace', so the ascii column on mixed.txt is\n"
        "the error handler running once per non-ASCII byte, not a decode rate"
    )


if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--child":
        {"info": child_info, "read": child_read, "throughput": child_throughput}[sys.argv[2]](sys.argv[3])
    else:
        main()
