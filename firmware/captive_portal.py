import network
import socket
import uasyncio as asyncio
import json
import machine

AP_SSID = "TroxlerSetup"
AP_IP = "192.168.4.1"

_done = False  # set True when config saved so tasks exit cleanly


def _start_ap():
    sta = network.WLAN(network.STA_IF)
    sta.active(False)
    ap = network.WLAN(network.AP_IF)
    ap.config(ssid=AP_SSID, security=0)
    ap.active(True)
    ap.ifconfig((AP_IP, "255.255.255.0", AP_IP, AP_IP))
    while not ap.active():
        pass
    print("AP started:", AP_SSID, "—", AP_IP)


def _dns_reply(data):
    """Return a DNS response pointing every query to AP_IP."""
    if len(data) < 12:
        return None
    resp = data[:2]             # transaction ID
    resp += b'\x81\x80'        # flags: standard response, recursion available
    resp += data[4:6]           # QDCOUNT (copy)
    resp += b'\x00\x01'        # ANCOUNT = 1
    resp += b'\x00\x00\x00\x00'  # NSCOUNT, ARCOUNT
    resp += data[12:]           # copy question section
    resp += b'\xc0\x0c'        # name: pointer to offset 12 (question name)
    resp += b'\x00\x01'        # type A
    resp += b'\x00\x01'        # class IN
    resp += b'\x00\x00\x00\x1e'  # TTL 30s
    resp += b'\x00\x04'        # rdlength 4
    resp += bytes([int(x) for x in AP_IP.split(".")])
    return resp


async def _dns_task():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", 53))
    sock.setblocking(False)
    while not _done:
        try:
            data, addr = sock.recvfrom(512)
            reply = _dns_reply(data)
            if reply:
                sock.sendto(reply, addr)
        except OSError:
            pass
        await asyncio.sleep_ms(10)
    sock.close()


SETUP_PAGE = """\
HTTP/1.0 200 OK\r\nContent-Type: text/html\r\n\r\n\
<!DOCTYPE html><html><head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Troxler Setup</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:sans-serif;background:#f4f4f4;display:flex;align-items:center;justify-content:center;min-height:100vh}}
.card{{background:#fff;border-radius:10px;padding:2rem;width:100%;max-width:400px;box-shadow:0 2px 12px rgba(0,0,0,.1)}}
h1{{font-size:1.1rem;color:#1a3a5c;margin-bottom:0.25rem}}
p{{font-size:0.8rem;color:#888;margin-bottom:1.5rem}}
label{{display:block;font-size:0.8rem;color:#555;margin-bottom:0.25rem;margin-top:0.75rem}}
input{{width:100%;padding:0.5rem 0.6rem;border:1px solid #ccc;border-radius:5px;font-size:0.95rem}}
.hint{{font-size:0.72rem;color:#aaa;margin-top:0.2rem}}
button{{margin-top:1.5rem;width:100%;padding:0.6rem;background:#1a3a5c;color:#fff;border:none;border-radius:5px;font-size:0.95rem;font-weight:600;cursor:pointer}}
.err{{color:#c0392b;font-size:0.82rem;margin-top:0.75rem;display:none}}
</style></head><body><div class="card">
<h1>Troxler 3241-C Setup</h1>
<p>Connect this device to your WiFi network.</p>
<form method="POST" action="/save">
<label>WiFi network name (SSID)</label>
<input name="ssid" required autocomplete="off">
<label>WiFi password</label>
<input name="password" type="password" autocomplete="off">
<label>Device hostname</label>
<input name="hostname" value="troxler" required>
<p class="hint">Access the dashboard at http://&lt;hostname&gt;.local after setup</p>
<label>Company name</label>
<input name="company" placeholder="e.g. Acme Paving Co.">
<p class="hint">Displayed in the dashboard header</p>
<label>Gauge model</label>
<input name="gauge_model" placeholder="e.g. 3241-C">
<label>Gauge serial number</label>
<input name="gauge_serial" placeholder="e.g. 1132">
<p class="hint">Found on the label on the back of the gauge control box</p>
<button type="submit">Save and connect</button>
</form>
<p class="err" id="err">{error}</p>
</div></body></html>
"""

SAVED_PAGE = """\
HTTP/1.0 200 OK\r\nContent-Type: text/html\r\n\r\n\
<!DOCTYPE html><html><head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Connecting...</title>
<style>body{{font-family:sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;background:#f4f4f4}}
.card{{background:#fff;border-radius:10px;padding:2rem;max-width:380px;text-align:center;box-shadow:0 2px 12px rgba(0,0,0,.1)}}
h1{{color:#2a7a2a;margin-bottom:0.5rem;font-size:1.1rem}}p{{color:#555;font-size:0.85rem}}</style>
</head><body><div class="card">
<h1>Connecting to WiFi&hellip;</h1>
<p>The device is rebooting and joining your network.<br>
Connect your device back to your normal WiFi, then visit<br>
<strong>http://{hostname}.local</strong></p>
</div></body></html>
"""

REDIRECT = "HTTP/1.0 302 Found\r\nLocation: http://{}/\r\n\r\n".format(AP_IP)


def _parse_form(body):
    """Parse application/x-www-form-urlencoded body into a dict."""
    out = {}
    for pair in body.split("&"):
        if "=" in pair:
            k, v = pair.split("=", 1)
            out[_url_decode(k)] = _url_decode(v)
    return out


def _url_decode(s):
    s = s.replace("+", " ")
    out = ""
    i = 0
    while i < len(s):
        if s[i] == "%" and i + 2 < len(s):
            out += chr(int(s[i+1:i+3], 16))
            i += 3
        else:
            out += s[i]
            i += 1
    return out


async def _http_task():
    global _done
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", 80))
    srv.listen(2)
    srv.setblocking(False)

    while not _done:
        try:
            conn, addr = srv.accept()
        except OSError:
            await asyncio.sleep_ms(50)
            continue

        try:
            request = b""
            conn.setblocking(False)
            for _ in range(20):
                try:
                    request += conn.recv(1024)
                except OSError:
                    pass
                await asyncio.sleep_ms(20)
                if b"\r\n\r\n" in request:
                    break

            # Read body if Content-Length says there's more
            if b"\r\n\r\n" in request:
                header_part, body_so_far = request.split(b"\r\n\r\n", 1)
                cl = 0
                for hline in header_part.split(b"\r\n"):
                    if hline.lower().startswith(b"content-length:"):
                        try:
                            cl = int(hline.split(b":", 1)[1].strip())
                        except Exception:
                            pass
                while len(body_so_far) < cl:
                    try:
                        chunk = conn.recv(1024)
                        if chunk:
                            body_so_far += chunk
                    except OSError:
                        pass
                    await asyncio.sleep_ms(20)
                request = header_part + b"\r\n\r\n" + body_so_far

            text = request.decode("utf-8", "replace")
            first_line = text.split("\r\n")[0]
            method = first_line.split(" ")[0]
            path = first_line.split(" ")[1] if " " in first_line else "/"

            if method == "POST" and path == "/save":
                body = text.split("\r\n\r\n", 1)[1] if "\r\n\r\n" in text else ""
                form = _parse_form(body.strip())
                ssid = form.get("ssid", "").strip()
                password = form.get("password", "")
                hostname = form.get("hostname", "troxler").strip()

                if ssid:
                    try:
                        with open("config.json", "r") as f:
                            cfg = json.load(f)
                    except OSError:
                        cfg = {}
                    cfg["wifi_ssid"] = ssid
                    cfg["wifi_password"] = password
                    cfg["hostname"] = hostname
                    company = form.get("company", "").strip()
                    if company:
                        cfg["company"] = company
                    gauge_model = form.get("gauge_model", "").strip()
                    if gauge_model:
                        cfg["gauge_model"] = gauge_model
                    gauge_serial = form.get("gauge_serial", "").strip()
                    if gauge_serial:
                        cfg["gauge_serial"] = gauge_serial
                    with open("config.json", "w") as f:
                        json.dump(cfg, f)

                    conn.send(SAVED_PAGE.format(hostname=hostname).encode())
                    conn.close()
                    _done = True
                    await asyncio.sleep_ms(500)
                    machine.reset()
                    return
                else:
                    conn.send(SETUP_PAGE.format(error="SSID cannot be empty.").encode())

            elif path == "/" or path == "/generate_204" or path.startswith("/hotspot"):
                conn.send(SETUP_PAGE.format(error="").encode())
            else:
                conn.send(REDIRECT.encode())

        except Exception as e:
            print("portal http error:", e)
        finally:
            conn.close()

    srv.close()


async def run():
    """Start the captive portal and block until WiFi is configured."""
    _start_ap()
    await asyncio.gather(
        _dns_task(),
        _http_task(),
    )
