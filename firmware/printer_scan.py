import socket
import uasyncio as asyncio
import network

# Scan state — read by web.py
scan_status = "idle"   # "idle" | "scanning" | "done"
scan_results = []      # list of {"ip": "x.x.x.x"} dicts


def _local_subnet():
    """Return (base, own_ip) e.g. ("192.168.1.", "192.168.1.42")"""
    wlan = network.WLAN(network.STA_IF)
    ip = wlan.ifconfig()[0]
    base = ip.rsplit(".", 1)[0] + "."
    return base, ip


def _try_port9100(ip, timeout_ms=150):
    """Return True if port 9100 accepts a connection."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(timeout_ms / 1000)
        s.connect((ip, 9100))
        s.close()
        return True
    except OSError:
        return False


async def run_scan():
    global scan_status, scan_results
    scan_status = "scanning"
    scan_results = []

    base, own_ip = _local_subnet()

    for i in range(1, 255):
        if scan_status == "idle":
            return  # cancelled
        ip = base + str(i)
        if ip == own_ip:
            continue
        if _try_port9100(ip):
            scan_results.append({"ip": ip})
        await asyncio.sleep_ms(0)  # yield to web server between each host

    scan_status = "done"


def start_scan():
    global scan_status, scan_results
    if scan_status == "scanning":
        return  # already running
    scan_status = "scanning"
    scan_results = []
    asyncio.create_task(run_scan())


def cancel_scan():
    global scan_status
    scan_status = "idle"
