"""Drive the CheckMoto PWA in Chrome on the Android emulator over DevTools (CDP).

Flow: VIN gate -> community/NHTSA block -> checklist (demo fill) -> evidence (consent)
-> verdict -> confirm it is unchanged. Prints one line per step; exits 1 on the
first failure.

Requires: the web dev server on :3000, the API on :8000, `adb reverse` working, and
`websocket-client` installed (`.venv/Scripts/python tests/android_flow.py`).
"""

import json
import os
import re
import subprocess
import sys
import time
import urllib.request

import websocket

ADB = os.path.expandvars(r"%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe")
URL = "http://localhost:3000/?app=1&android=7"


def adb(*args: str) -> str:
    return subprocess.run([ADB, *args], capture_output=True, text=True).stdout


def fail(message: str) -> None:
    print(f"android FAIL: {message}")
    sys.exit(1)


def tap_text(label: str) -> bool:
    adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
    xml = adb("shell", "cat", "/sdcard/ui.xml")
    match = re.search(rf'text="{re.escape(label)}"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml)
    if not match:
        return False
    x1, y1, x2, y2 = map(int, match.groups())
    adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
    return True


def connect() -> websocket.WebSocket:
    adb("forward", "tcp:9222", "localabstract:chrome_devtools_remote")
    for _ in range(60):
        try:
            pages = json.load(urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5))
            page = next((p for p in pages if p.get("type") == "page" and "localhost:3000" in p.get("url", "")), None)
            if page:
                return websocket.create_connection(page["webSocketDebuggerUrl"], timeout=240, suppress_origin=True)
        except Exception:
            pass
        time.sleep(2)
    fail("Chrome DevTools page for localhost:3000 never appeared")


class Page:
    def __init__(self, ws: websocket.WebSocket) -> None:
        self.ws = ws
        self.next_id = 1

    def eval(self, expression: str):
        msg_id = self.next_id
        self.next_id += 1
        self.ws.send(json.dumps({
            "id": msg_id,
            "method": "Runtime.evaluate",
            "params": {"expression": expression, "awaitPromise": True, "returnByValue": True},
        }))
        while True:
            reply = json.loads(self.ws.recv())
            if reply.get("id") == msg_id:
                result = reply.get("result", {}).get("result", {})
                return result.get("value")

    def wait_for(self, text: str, seconds: int) -> bool:
        deadline = time.time() + seconds
        needle = json.dumps(text)
        while time.time() < deadline:
            if self.eval(f"document.body.innerText.includes({needle})"):
                return True
            time.sleep(2)
        return False

    def click(self, label: str) -> bool:
        needle = json.dumps(label)
        return bool(self.eval(
            f"(() => {{ const b = Array.from(document.querySelectorAll('button')).find(e => e.textContent.trim() === {needle} && !e.disabled); if (!b) return false; b.click(); return true; }})()"
        ))

    def body(self, limit: int = 300) -> str:
        return self.eval(f"document.body.innerText.slice(0, {limit})") or ""


def set_vin(page: Page, vin: str) -> None:
    page.eval(
        "(() => { const i = document.querySelector('#vin-input'); "
        "const k = Object.keys(i).find(k => k.startsWith('__reactProps')); "
        f"i[k].onChange({{ target: {{ value: {json.dumps(vin)} }} }}); return true; }})()"
    )


def main() -> None:
    adb("reverse", "tcp:3000", "tcp:3000")
    adb("reverse", "tcp:8000", "tcp:8000")
    adb("shell", "am", "force-stop", "com.android.chrome")
    adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", URL, "com.android.chrome")
    time.sleep(6)
    if tap_text("Use without an account"):
        print("android: dismissed Chrome first-run screen")
        time.sleep(4)
        adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", URL, "com.android.chrome")

    page = Page(connect())
    page.eval("localStorage.clear()")
    page.eval("location.reload()")
    time.sleep(3)
    if not page.wait_for("Start with the VIN", 90):
        fail("VIN gate not visible")
    print("android: VIN gate visible")

    set_vin(page, "1HGCM82633A004352")
    time.sleep(1)
    if not page.click("Check VIN"):
        fail("Check VIN button not enabled")
    if not page.wait_for("Start inspection", 60):
        fail("VIN not resolved to a vehicle")
    if not page.wait_for("recalls ·", 60):
        fail("history block never loaded")
    time.sleep(1)
    body = page.body(4000)
    community = "prior CheckMoto inspection" in body or "No records found" in body
    if not community or "NHTSA" not in body:
        fail("community history or NHTSA wording missing")
    print("android: VIN resolved, community history and NHTSA wording present")

    page.click("Start inspection")
    if not page.wait_for("1 of 18", 60):
        fail("checklist did not open")
    if not page.click("Fill demo answers"):
        fail("demo auto-fill not available (is NEXT_PUBLIC_DEMO=1?)")
    time.sleep(1)
    if not page.click("Evidence →"):
        fail("Evidence step not reachable")
    if not page.wait_for("Back up your answers", 30):
        fail("evidence step did not open")
    bundles = page.eval("(document.body.innerText.match(/\\d\\/\\d verified/g) || []).length")
    consent_cards = page.eval("Array.from(document.querySelectorAll('button')).filter(b => b.textContent.trim() === 'I agree').length")
    if bundles != 5:
        fail(f"expected 5 evidence bundles, found {bundles}")
    print(f"android: evidence -> {bundles} bundles, {consent_cards} consent prompts")

    for _ in range(consent_cards):
        page.click("I agree")
        time.sleep(1)
    if not page.wait_for("Record 15 seconds", 20) and not page.wait_for("Record again", 5):
        fail("record control not visible after consent")
    print("android: consent accepted -> record/upload and photo controls visible")

    if not page.click("Get the verdict"):
        fail("Get the verdict not available")
    if not page.wait_for("Say this to the seller", 300):
        fail("verdict never appeared")
    body = page.body(1500)
    grade = re.search(r"\n([A-F]\+?)\n(\d+)\n", body)
    print(f"android: verdict {grade.group(1) if grade else '?'} {grade.group(2) if grade else '?'}, "
          f"A+ withheld: {'withheld until media' in body or 'A+ is withheld' in body}")

    if not page.click("Check it's unchanged"):
        fail("check-unchanged action not available")
    if not page.wait_for("Unchanged since it was saved", 60):
        fail("saved verdict did not report unchanged")
    if page.eval("document.body.innerText.includes('SHA-256')"):
        fail("hash is visible to the buyer")
    print("android: verdict unchanged since saved; no hash shown")
    print("android: PASS")


if __name__ == "__main__":
    main()
