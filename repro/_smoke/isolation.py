import errno
import os

from _banner import banner

banner()

print(f"uid: {os.getuid()}")
print(f"/Users exists: {os.path.exists('/Users')}")
print(f"/home exists with entries: {os.path.isdir('/home') and bool(os.listdir('/home'))}")


def try_write(path):
    try:
        with open(path, "w") as handle:
            handle.write("x")
    except OSError as exc:
        return f"failed {errno.errorcode.get(exc.errno, exc.errno)}"
    os.remove(path)
    return "ok"


print(f"write /repro/_smoke/probe: {try_write('/repro/_smoke/probe')}")
print(f"write /probe: {try_write('/probe')}")
print(f"write /tmp/probe: {try_write('/tmp/probe')}")
