"""LAN address and Wi-Fi name discovery (plan §12.2). Pure helpers, no Django imports."""

import ipaddress
import re
import subprocess
import sys
import time

import ifaddr

_VIRTUAL_MARKERS = (
    "vethernet",
    "wsl",
    "virtualbox",
    "vmware",
    "docker",
    "loopback",
    "vbox",
    "hyper-v",
)


def lan_ipv4_addresses() -> list[str]:
    """Private IPv4 addresses of real network adapters, best candidates first."""
    found: list[tuple[int, str]] = []
    for adapter in ifaddr.get_adapters():
        label = f"{adapter.nice_name} {adapter.name}".lower()
        virtual = any(marker in label for marker in _VIRTUAL_MARKERS)
        for ip in adapter.ips:
            if not ip.is_IPv4:
                continue
            addr = ipaddress.ip_address(ip.ip)
            if addr.is_loopback or addr.is_link_local or not addr.is_private:
                continue
            found.append((1 if virtual else 0, str(addr)))
    found.sort(key=lambda item: item[0])
    return [addr for _, addr in found]


def base_url(request=None, port: int | None = None) -> str:
    """http://<lan-ip>:<port> for building links students can open on their phones."""
    if port is None:
        port = int(request.get_port()) if request is not None else 8000
    addresses = lan_ipv4_addresses()
    host = (
        addresses[0]
        if addresses
        else (request.get_host().split(":")[0] if request else "127.0.0.1")
    )
    return f"http://{host}:{port}"


# --- the Wi-Fi network this computer is connected to --------------------------------------------

_WIFI_CACHE_SECONDS = 15
_wifi_cache: tuple[float, dict[str, str]] | None = None


def _netsh_interfaces() -> str:
    """What Windows says about its Wi-Fi adapters; "" elsewhere or when it does not answer."""
    if sys.platform != "win32":
        return ""
    try:
        done = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            timeout=3,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.decode("oem", "replace")


def _parse_wifi(text: str) -> dict[str, str]:
    """{adapter GUID: network name} of the connected adapters. Only the labels GUID and SSID are
    read: Windows does not translate them. A name the console could not spell (it comes out with
    question marks) is left out: no name is better than a wrong one."""
    found: dict[str, str] = {}
    guid = ""
    for line in text.splitlines():
        match = re.match(r"\s*(GUID|SSID)\s*:\s?(.*?)\s*$", line)
        if not match:
            continue
        label, value = match.groups()
        if label == "GUID":
            guid = value.strip("{}").casefold()
        elif guid and value and "?" not in value and "\ufffd" not in value:
            found[guid] = value
    return found


def wifi_name(ip: str) -> str:
    """Name (SSID) of the Wi-Fi network behind this address of the computer, "" when unknown:
    connected by cable, not Windows, or Windows does not tell."""
    global _wifi_cache
    guid = next(
        (
            str(adapter.name).strip("{}").casefold()
            for adapter in ifaddr.get_adapters()
            if any(item.ip == ip for item in adapter.ips)
        ),
        None,
    )
    if guid is None:
        return ""
    now = time.monotonic()
    if _wifi_cache is None or now - _wifi_cache[0] > _WIFI_CACHE_SECONDS:
        _wifi_cache = (now, _parse_wifi(_netsh_interfaces()))
    return _wifi_cache[1].get(guid, "")
