"""Flashing a running board over the network: helpers without any UI.

The real work is done by the bundled netflash.sh. Its source of truth is
https://github.com/cyryllo/banana-a20/tree/master/netflash - do not edit the
copy here, update it with packaging/update-netflash.sh.
"""

import concurrent.futures
import ipaddress
import json
import os
import shutil
import signal
import socket
import subprocess

from PyQt5.QtCore import QThread, pyqtSignal

NETFLASH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "netflash.sh")
IMAGE_EXTENSIONS = (".img", ".img.xz", ".img.zst", ".img.gz")
PREFIX = "@netflash "

# Interfaces of containers and virtual machines: no real boards there.
SKIP_INTERFACES = ("docker", "br-", "veth", "virbr", "vnet", "tun", "tap", "wg")
MAX_HOSTS = 1024


def missing_tools():
    return [t for t in ("ssh", "curl", "xz", "python3", "ping", "dpkg-deb") if not shutil.which(t)]


def command(board, user, key="", image=None):
    """Command line for netflash. image=None only reads what the board is."""
    cmd = ["bash", NETFLASH, "--machine", "--board", board, "--user", user]
    if key:
        cmd += ["--key", key]
    return cmd + (["--info"] if image is None else ["--yes", "--image", image])


def environment(password):
    """The password goes through the environment: an option would be visible
    to every user of the computer in the process list."""
    env = dict(os.environ)
    env.pop("NETFLASH_PASSWORD", None)
    if password:
        env["NETFLASH_PASSWORD"] = password
    return env


def parse_line(line):
    """'@netflash stage=send percent=5' -> {'stage': 'send', 'percent': '5'}.

    Lines about the board (model=, system=) hold one key, and the value may
    contain spaces. Returns None for ordinary output."""
    line = line.strip()
    if not line.startswith(PREFIX):
        return None
    rest = line[len(PREFIX):]
    key, _, value = rest.partition("=")
    if key in ("stage",):
        return dict(p.split("=", 1) for p in rest.split() if "=" in p)
    return {key: value}


def local_networks():
    """IPv4 networks of this computer that are small enough to scan."""
    try:
        out = subprocess.run(["ip", "-j", "-4", "addr"], capture_output=True, text=True, timeout=5).stdout
        interfaces = json.loads(out or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    result = []
    for itf in interfaces:
        if itf.get("ifname", "").startswith(SKIP_INTERFACES):
            continue
        for a in itf.get("addr_info", []):
            net = ipaddress.ip_interface(f"{a['local']}/{a['prefixlen']}")
            if net.ip.is_loopback or not net.ip.is_private:
                continue
            if 2 < net.network.num_addresses <= MAX_HOSTS:
                result.append(net)
    return result


def probe(ip):
    """(ip, SSH banner) when something answers with SSH, else None."""
    try:
        with socket.create_connection((ip, 22), timeout=1.5) as s:
            s.settimeout(3)
            banner = s.recv(128).decode("ascii", "replace").split("\n")[0].strip()
    except OSError:
        return None
    return (ip, banner) if banner.startswith("SSH-") else None


def host_name(ip):
    try:
        out = subprocess.run(["getent", "hosts", ip], capture_output=True, text=True, timeout=3).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""
    parts = out.split()
    return parts[1].split(".")[0] if len(parts) > 1 else ""


class ScanThread(QThread):
    """Looks for computers with SSH in the local network."""
    done = pyqtSignal(list)

    def run(self):
        own, targets = set(), []
        for itf in local_networks():
            own.add(str(itf.ip))
            targets += [str(h) for h in itf.network.hosts()]
        targets = [t for t in dict.fromkeys(targets) if t not in own]
        with concurrent.futures.ThreadPoolExecutor(128) as pool:
            found = [r for r in pool.map(probe, targets) if r]
            names = list(pool.map(lambda r: host_name(r[0]), found))
        self.done.emit([(ip, name, banner) for (ip, banner), name in zip(found, names)])


def stop_group(proc):
    """Stops netflash together with the ssh and python it started."""
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except (OSError, ProcessLookupError):
        pass
