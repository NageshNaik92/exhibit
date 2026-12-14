"""Take screenshots with an installed Chrome, Edge or Chromium.

It talks to the browser over the DevTools protocol, so it needs neither Node nor
Playwright. The browser runs without a window, with an empty temporary profile:
it never sees the user's own tabs, cookies or sign-ins.
"""
import base64
import http.client
import json
import os
import shutil
import socket
import struct
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from .shell import stop

VIEWPORTS = {"desktop": (1280, 800, 1, False), "mobile": (390, 844, 2, True)}
MAX_HEIGHT = 8000
NAMES = ("google-chrome", "google-chrome-stable", "chrome", "chromium", "chromium-browser", "msedge", "microsoft-edge",
         "microsoft-edge-stable")
MAC = ("Google Chrome", "Microsoft Edge", "Chromium")
WINDOWS = ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe", "Chromium/Application/chrome.exe")


class BrowserError(Exception):
    """The screenshot couldn't be taken. The message says why."""


def find_browser():
    """Return the path of a browser, or None. EXHIBIT_BROWSER overrides the search."""
    chosen = os.environ.get("EXHIBIT_BROWSER")
    if chosen:
        return chosen if Path(chosen).is_file() else None
    places = [shutil.which(name) for name in NAMES]
    places += ["/Applications/%s.app/Contents/MacOS/%s" % (name, name) for name in MAC]
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
        if os.environ.get(variable):
            places += [os.path.join(os.environ[variable], path) for path in WINDOWS]
    return next((place for place in places if place and Path(place).is_file()), None)


def screenshot(url, out, clicks=(), wait=None, viewport="desktop", full=False, timeout=30):
    """Save a PNG and return what the page is: its title, address, size and first words."""
    browser = find_browser()
    if browser is None:
        raise BrowserError("no browser found. Install Chrome, Edge or Chromium, or set EXHIBIT_BROWSER to its path")
    out = Path(out)
    if out.suffix.lower() != ".png":
        raise BrowserError("the file name must end in .png")
    profile = Path(tempfile.mkdtemp(prefix="exhibit-"))
    command = [browser, "--headless=new", "--remote-debugging-port=0", "--user-data-dir=%s" % profile, "--no-first-run",
               "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--hide-scrollbars", "--mute-audio"]
    if hasattr(os, "geteuid") and os.geteuid() == 0:  # such as in a container, where the sandbox can't run as root
        command.append("--no-sandbox")
    process = subprocess.Popen(
        command + ["about:blank"], start_new_session=os.name != "nt",
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    page = None
    try:
        deadline = time.time() + timeout
        page = _Page(_page_address(process, profile, deadline), deadline)
        width, height, scale, mobile = VIEWPORTS[viewport]
        image, about = _capture(page, _as_url(url), clicks, wait, (width, height, scale, mobile), full)
    except (OSError, http.client.HTTPException, ValueError, KeyError) as error:
        raise BrowserError("the browser stopped responding: %s" % error)
    finally:
        if page is not None:
            page.close()
        stop(process)
        for _ in range(20):  # on Windows, files stay locked for a moment after the browser stops
            shutil.rmtree(str(profile), ignore_errors=True)
            if not profile.exists():
                break
            time.sleep(0.1)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(image)
    return about


def _capture(page, url, clicks, wait, size, full):
    width, height, scale, mobile = size
    for domain in ("Page", "Network", "Runtime"):
        page.call(domain + ".enable")
    page.call("Page.setLifecycleEventsEnabled", enabled=True)
    page.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=scale, mobile=mobile)
    page.events.clear()
    opened = page.call("Page.navigate", url=url)
    if opened.get("errorText"):
        raise BrowserError("%s didn't open: %s. Is the app running?" % (url, opened["errorText"]))
    page.wait_for("Page.loadEventFired", lambda event: True, "the page didn't finish loading")
    page.settle()
    for event in page.events:
        if event["method"] == "Network.responseReceived" and event["params"].get("type") == "Document" \
                and event["params"].get("frameId") == opened["frameId"] and event["params"]["response"]["status"] >= 400:
            raise BrowserError("%s returned an error: HTTP %d" % (url, event["params"]["response"]["status"]))
    for selector in clicks:
        place = page.find(selector)
        for kind in ("mousePressed", "mouseReleased"):
            page.call("Input.dispatchMouseEvent", type=kind, x=place["x"], y=place["y"], button="left", clickCount=1)
        page.settle()
    if wait:
        page.find(wait)
    options = {"format": "png"}
    if full:
        content = page.call("Page.getLayoutMetrics")["cssContentSize"]
        # A page that isn't made for phones is laid out wider, so shrink it to fit, as a phone does.
        shrink = min(1, width / content["width"])
        height = int(min(max(content["height"] * shrink, height), MAX_HEIGHT))
        options.update(captureBeyondViewport=True, clip={
            "x": 0, "y": 0, "width": width / shrink, "height": height / shrink, "scale": shrink})
    about = page.evaluate("({title: document.title, url: location.href, text: (document.body ? document.body.innerText : '')})")
    image = base64.b64decode(page.call("Page.captureScreenshot", **options)["data"])
    return image, {"title": about["title"], "url": about["url"], "size": (width * scale, height * scale),
                   "text": " ".join(about["text"].split())[:200]}


def _as_url(url):
    if "://" in url:
        if urlsplit(url).scheme not in ("http", "https", "file"):
            raise BrowserError("the address must start with http://, https:// or file://")
        return url
    if Path(url).is_file():
        return Path(url).resolve().as_uri()
    raise BrowserError("%s isn't a file. A web address needs http:// in front" % url)


def _page_address(process, profile, deadline):
    """Wait for the browser to start, then return (port, path) of its page."""
    ready = profile / "DevToolsActivePort"
    while time.time() < deadline:
        if process.poll() is not None:
            raise BrowserError("the browser closed straight away (exit code %d)" % process.returncode)
        try:
            lines = ready.read_text(encoding="ascii").split()
        except OSError:
            lines = []
        if len(lines) == 2:
            connection = http.client.HTTPConnection("127.0.0.1", int(lines[0]), timeout=5)
            try:
                connection.request("GET", "/json/list")
                pages = json.loads(connection.getresponse().read().decode("utf-8"))
            finally:
                connection.close()
            for page in pages:
                if page.get("type") == "page":
                    return int(lines[0]), urlsplit(page["webSocketDebuggerUrl"]).path
        time.sleep(0.05)
    raise BrowserError("the browser didn't start in time")


class _Page:
    """One browser tab, over a small WebSocket client."""

    def __init__(self, address, deadline):
        port, path = address
        self.deadline, self.number, self.events, self.data = deadline, 0, [], b""
        self.socket = socket.create_connection(("127.0.0.1", port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        self.socket.sendall((
            "GET %s HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, port, key)).encode("ascii"))
        while b"\r\n\r\n" not in self.data:
            self._receive()
        head, self.data = self.data.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise BrowserError("the browser refused the connection")

    def close(self):
        self.socket.close()

    def call(self, method, **params):
        self.number += 1
        number = self.number
        self._send(json.dumps({"id": number, "method": method, "params": params}).encode("utf-8"))
        while True:
            message = self._next("the browser didn't answer %s" % method)
            if message.get("id") == number:
                if "error" in message:
                    raise BrowserError("%s failed: %s" % (method, message["error"].get("message")))
                return message["result"]

    def evaluate(self, expression):
        result = self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in result:
            raise BrowserError("the page reported an error: %s" % result["exceptionDetails"].get("text"))
        return result["result"].get("value")

    def find(self, selector):
        """Wait until an element is visible, and bring it into view. Return its centre."""
        script = """(() => {
            let e; try { e = document.querySelector(%s) } catch (_) { return 'invalid' }
            if (!e) return null;
            e.scrollIntoView({block: 'nearest', behavior: 'instant'});
            const r = e.getBoundingClientRect(), s = getComputedStyle(e);
            if (!r.width || !r.height || s.visibility === 'hidden') return null;
            return {x: r.x + r.width / 2, y: r.y + r.height / 2};
        })()""" % json.dumps(selector)
        limit = min(self.deadline, time.time() + 10)
        while time.time() < limit:
            place = self.evaluate(script)
            if place == "invalid":
                raise BrowserError("%s isn't a valid CSS selector" % selector)
            if place:
                return place
            time.sleep(0.1)
        raise BrowserError("nothing visible on the page matches %s" % selector)

    def wait_for(self, method, wanted, message):
        seen = 0
        while True:
            for event in self.events[seen:]:
                if event["method"] == method and wanted(event["params"]):
                    return
            seen = len(self.events)
            self._next(message)

    def settle(self, quiet=0.5, longest=5):
        """Wait until the network has been quiet for a moment, but not for ever."""
        limit, last = time.time() + longest, time.time()
        while time.time() < limit and time.time() - last < quiet:
            count = len(self.events)
            self.evaluate("new Promise(done => setTimeout(done, 100))")
            if any(event["method"].startswith("Network.") for event in self.events[count:]):
                last = time.time()

    def _next(self, message):
        """Return the next message. Events are also kept."""
        if time.time() > self.deadline:
            raise BrowserError(message + " in time")
        try:
            found = json.loads(self._frame().decode("utf-8"))
        except socket.timeout:
            raise BrowserError(message + " in time")
        if "method" in found:
            self.events.append(found)
        return found

    def _receive(self):
        part = self.socket.recv(1 << 16)
        if not part:
            raise BrowserError("the browser closed the connection")
        self.data += part

    def _take(self, count):
        while len(self.data) < count:
            self._receive()
        taken, self.data = self.data[:count], self.data[count:]
        return taken

    def _frame(self):
        """Read one whole message, which may arrive in several frames."""
        message = b""
        while True:
            first, second = self._take(2)
            length = second & 127
            if length == 126:
                length = struct.unpack(">H", self._take(2))[0]
            elif length == 127:
                length = struct.unpack(">Q", self._take(8))[0]
            part, kind = self._take(length), first & 15
            if kind == 8:
                raise BrowserError("the browser closed the connection")
            if kind == 9:
                self._send(part, 10)
            elif kind < 3:
                message += part
                if first & 128:
                    return message

    def _send(self, data, kind=1):
        length = len(data)
        if length < 126:
            size = struct.pack(">B", 128 | length)
        elif length < 1 << 16:
            size = struct.pack(">BH", 128 | 126, length)
        else:
            size = struct.pack(">BQ", 128 | 127, length)
        mask = os.urandom(4)
        masked = bytes(byte ^ mask[i % 4] for i, byte in enumerate(data))
        self.socket.sendall(bytes([128 | kind]) + size + mask + masked)
