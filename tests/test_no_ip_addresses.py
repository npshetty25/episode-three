"""No IPv4 address in tracked text files except a small allow-list (TASK 024 fix-up, before the repo goes public).
Checks CURRENT files only; git history is kept on purpose (the commit hashes prove the test locks preceded the results)."""
import ipaddress
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FULL = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
OCTET = r"(?:25[0-5]|2[0-4]\d|1?\d?\d)"
PARTIAL = re.compile(rf"(?<![\d.]){OCTET}\.{OCTET}\.(?:{OCTET}\.)?x(?:\.x)?(?![\w.])")   # three octets then "x", or two then "x.x"
ALLOWED = {"0.0.0.0", "127.0.0.1",
           "8.8.8.8"}                     # Google Public DNS: advice in db.py's error message and devlog 006
DOCUMENTATION = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]   # RFC 5737


def allowed(text):
    if text in ALLOWED:
        return True
    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return True                       # not an address (e.g. 999.1.2.3)
    return any(address in network for network in DOCUMENTATION)


def tracked_text_files():
    names = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    for name in names:
        data = (ROOT / name).read_bytes() if (ROOT / name).is_file() else b""
        if b"\0" not in data:
            yield name, data.decode("utf-8", errors="replace")


def test_no_ip_address_outside_the_allow_list_in_tracked_files():
    found = []
    for name, text in tracked_text_files():
        for number, line in enumerate(text.splitlines(), 1):
            found += [f"{name}:{number}: {m.group(0)}" for m in FULL.finditer(line) if not allowed(m.group(0))]
            found += [f"{name}:{number}: {m.group(0)} (partial)" for m in PARTIAL.finditer(line)]
    assert not found, "redact these addresses:\n" + "\n".join(found)


# Example addresses are joined from pieces (the private 10/8 range), so this tracked file contains none literally.
HOME, LAN, PART_3, PART_2 = "10.20." + "30.40", "10.1." + "2.3", "10.20." + "30.x", "10.20." + "x.x"


def test_the_patterns_catch_full_and_partial_addresses_but_not_versions():
    assert FULL.findall(f"home {HOME}, lan {LAN}, local 127.0.0.1") == [HOME, LAN, "127.0.0.1"]
    assert FULL.findall("pip 25.1.1 -> 26.2.1, streamlit 1.68.0") == []
    assert [m.group(0) for m in PARTIAL.finditer(f"www -> {PART_3} CloudFront, lan {PART_2}")] == [PART_3, PART_2]
    assert not PARTIAL.search("a 0.358.** bold number")
    assert allowed("192.0.2.10") and allowed("8.8.8.8") and not allowed(HOME)
