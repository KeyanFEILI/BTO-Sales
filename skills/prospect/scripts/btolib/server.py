"""The run's page: the form, then live progress, then the results. Served on this machine only.

The page talks to this small server; the server reads and writes the run folder. It
accepts connections from this computer only, and every address carries a random token,
so another program or web page cannot read or submit a request.
"""
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import db, integrations, plan, render, store
from .brief import normalise, summary
from . import checks
from .core import BTO, Refused, catalog, fields, now_iso, page_file, read_json, version, write_json
from .run import Run

IDLE_AFTER_DONE = 30 * 60
MAX_AGE = 24 * 3600


def _choices():
    cat = catalog()
    return {"services": list(cat["services"]), "countries": cat["countries"], "industries": list(cat["industries"]),
            "revenue_minimums": cat["revenue_minimums"], "revenue_maximums": cat["revenue_maximums"],
            "company_counts": cat["company_counts"], "web": {"presence": cat["web"]["presence"],
            "employee_bands": list(cat["web"]["employee_bands"]),
            "employee_edges": [span[0] for span in cat["web"]["employee_bands"].values()], "contact_levels": cat["web"]["contact_levels"]},
            "max_company_count": cat["settings"]["max_company_count"], "default_geography": cat["web"]["default_geography"]}


def make_handler(run, token, touched):
    prefix = f"/{token}/"

    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        server_version = "BTOSales"

        def log_message(self, *args):
            pass

        def _send(self, code, body, kind="application/json; charset=utf-8", extra=None):
            data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for key, value in (extra or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def _allowed(self):
            host = (self.headers.get("Host") or "").split(":")[0]
            origin = self.headers.get("Origin")
            local = host in ("127.0.0.1", "localhost")
            same = origin is None or origin.startswith("http://127.0.0.1:") or origin.startswith("http://localhost:")
            return local and same and self.path.startswith(prefix)

        def _body(self):
            length = min(int(self.headers.get("Content-Length") or 0), 200_000)
            return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

        def do_GET(self):
            touched[0] = time.time()
            if not self._allowed():
                return self._send(404, {"error": "not found"})
            route = self.path[len(prefix):].split("?")[0]
            if route == "":
                prefill_path = run.folder / "prefill.json"
                boot = {"version": version(), "fields": fields(), "choices": _choices(), "defaults": catalog()["defaults"],
                        "prefill": read_json(prefill_path) if prefill_path.exists() else None, "run": run.state["id"]}
                page = page_file("run.html")
                run.log("page-opened")
                return self._send(200, page.replace("/*BOOT*/null", json.dumps(boot, ensure_ascii=False).replace("</", "<\\/")), "text/html; charset=utf-8")
            if route == "connections":
                return self._send(200, integrations.connections())
            if route == "state":
                data = plan.progress(Run(run.folder))  # a fresh read: other processes write the run's files
                prefill_path = run.folder / "prefill.json"
                if data["status"] == "form" and prefill_path.exists():
                    data["prefill"] = read_json(prefill_path)
                    data["prefill_at"] = prefill_path.stat().st_mtime
                data["submitted"] = run.brief is not None
                return self._send(200, data)
            if route == "results" and (run.folder / "results.html").exists():
                run.log("results-opened")
                return self._send(200, (run.folder / "results.html").read_bytes(), "text/html; charset=utf-8")
            if route in ("results.csv", "results.xlsx") and (run.folder / route).exists():
                kind = "text/csv; charset=utf-8" if route.endswith("csv") else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                run.log("taken", how=route.rsplit(".", 1)[1])
                return self._send(200, (run.folder / route).read_bytes(), kind,
                                  {"Content-Disposition": f'attachment; filename="bto-prospects-{run.state["id"]}.{route.rsplit(".", 1)[1]}"'})
            return self._send(404, {"error": "not found"})

        def do_POST(self):
            touched[0] = time.time()
            if not self._allowed():
                return self._send(404, {"error": "not found"})
            route = self.path[len(prefix):]
            try:
                if route == "count":
                    brief = normalise(self._body(), lenient=True)
                    delivered = store.delivered_ids(brief["services"]) if brief["skip_delivered"] else set()
                    return self._send(200, {"ok": True, "summary": summary(brief), **db.preview(brief, delivered)})
                if route == "submit":
                    if run.brief is not None:
                        return self._send(200, {"ok": True, "already": True})
                    brief = normalise(self._body())
                    write_json(run.folder / "brief.json", brief)
                    run.log("submitted", by="page")
                    return self._send(200, {"ok": True})
                if route == "stop":
                    write_json(run.folder / "stop.json", {"at": now_iso()})
                    run.log("stop-asked")
                    return self._send(200, {"ok": True})
                if route in integrations.KEYS:
                    if (self.headers.get("Origin") != "http://" + self.headers["Host"]
                            or self.headers.get_content_type() != "application/json"):
                        return self._send(403, {"error": "Use the live results page."})
                    url = self._body()["linkedin"]
                    try:
                        with lock:
                            result = integrations.act(Run(run.folder), route, url)
                    except Refused:
                        raise
                    except (KeyError, TypeError, ValueError, AttributeError, OSError):
                        raise Refused("Action interrupted. Check the provider before retrying.") from None
                    return self._send(200, {"ok": True, **result})
                if route == "export":
                    body = self._body()
                    name, content = render.download(read_json(run.folder / "results.json"), body["format"], body["selected"])
                    run.log("taken", how=body["format"])
                    return self._send(200, content, "application/octet-stream",
                                      {"Content-Disposition": f'attachment; filename="{name}"'})
                if route == "took":
                    run.log("taken", how="copy")
                    return self._send(200, {"ok": True})
                if route in ("wrong", "restore"):
                    # The person's verdict on one contact, given on the results page. The table and both files are
                    # written again at once, so what they copy or download never holds a person they threw out.
                    with lock:
                        fresh = Run(run.folder)
                        if fresh.state["status"] != "done":
                            raise Refused("The search is not finished yet.")
                        profile = checks.profile_key(str(self._body().get("linkedin") or ""))
                        if route == "wrong":
                            hit = plan.mark_wrong(fresh, profile, "marked wrong on the results page")
                        else:
                            hit = plan.restore(fresh, profile)
                        if not hit:
                            raise Refused("That person is not in this search.")
                        fresh.log("rejected" if route == "wrong" else "restored", by="page")
                        plan.render_again(fresh)
                        return self._send(200, {"ok": True, "data": read_json(run.folder / "results.json")})
                if route == "shutdown":
                    self._send(200, {"ok": True})
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                    return None
            except Refused as refusal:
                return self._send(200, {"ok": False, "error": refusal.what, "fix": refusal.fix})
            except (ValueError, KeyError, TypeError) as error:
                return self._send(200, {"ok": False, "error": "The request could not be read.", "fix": str(error)})
            return self._send(404, {"error": "not found"})

    return Handler


def serve(folder):
    """Run the page's server until the run is done and nobody has looked for a while."""
    run = Run(folder)
    token = secrets.token_urlsafe(9)
    touched = [time.time()]
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(run, token, touched))
    httpd.daemon_threads = True
    port = httpd.server_address[1]
    started = time.time()
    write_json(run.folder / "server.json", {"port": port, "pid": os.getpid(), "token": token,
                                            "url": f"http://127.0.0.1:{port}/{token}/", "started": now_iso()})
    threading.Thread(target=db.companies, daemon=True).start()  # warm the database for the live count

    def watchdog():
        while True:
            time.sleep(20)
            try:
                done = run.state["status"] == "done"
            except (OSError, ValueError, Refused):
                break
            if (done and time.time() - touched[0] > IDLE_AFTER_DONE) or time.time() - started > MAX_AGE:
                break
        httpd.shutdown()

    threading.Thread(target=watchdog, daemon=True).start()
    try:
        httpd.serve_forever()
    finally:
        try:
            (run.folder / "server.json").unlink()
        except OSError:
            pass


def launch(run, browser=True):
    """Start the server as its own process and return the page's address, or None when it cannot start."""
    log = open(run.folder / "server.log", "ab")
    arguments = [sys.executable, str(BTO), "serve", "--run", str(run.folder)]
    options = {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": log, "close_fds": True}
    attempts = []
    if os.name == "nt":
        base = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        attempts = [{"creationflags": base | subprocess.CREATE_BREAKAWAY_FROM_JOB}, {"creationflags": base}]
    else:
        attempts = [{"start_new_session": True}]
    started = False
    for extra in attempts:
        try:
            subprocess.Popen(arguments, **options, **extra)
            started = True
            break
        except OSError:
            continue
    if not started:
        return None
    info_path = run.folder / "server.json"
    for _ in range(60):
        if info_path.exists():
            try:
                url = read_json(info_path)["url"]
            except (ValueError, KeyError):
                time.sleep(0.1)
                continue
            if browser and not os.environ.get("BTO_SALES_NO_BROWSER"):
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
            return url
        time.sleep(0.1)
    return None


def page_url(run):
    path = run.folder / "server.json"
    if not path.exists():
        return None
    try:
        url = read_json(path)["url"]
        with urllib.request.urlopen(url + "state", timeout=1.5):
            return url
    except Exception:
        return None


def stop(run):
    url = page_url(run)
    if not url:
        return False
    try:
        request = urllib.request.Request(url + "shutdown", data=b"{}", method="POST", headers={"Content-Type": "application/json"})
        urllib.request.urlopen(request, timeout=2).read()
        return True
    except Exception:
        return False
