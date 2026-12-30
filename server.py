"""NimbusLab HTTP API and static console. Run locally with python server.py."""
import base64
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import time
from pathlib import Path
from urllib.parse import parse_qs
import engine as e
from database import Database

ROOT = Path(__file__).resolve().parent
PROD = os.environ.get("APP_ENV") == "production" or bool(os.environ.get("VERCEL"))
SECRET = os.environ.get("SESSION_SECRET", "" if PROD else "local-development-only-change-before-deployment")
READY = not PROD or (len(SECRET) >= 32 and bool(os.environ.get("DATABASE_URL")) and bool(os.environ.get("ADMIN_PASSWORD")))
if READY and len(SECRET) < 32:
    raise RuntimeError("Set SESSION_SECRET to at least 32 characters")
DB = Database() if READY else None

def initialize():
    demo = os.environ.get("DEMO_MODE", "false" if PROD else "true").lower() == "true"
    admin_pw = os.environ.get("ADMIN_PASSWORD", None if PROD else "NimbusAdmin!26")
    tenant_pw = os.environ.get("TENANT_PASSWORD", None if PROD else "NimbusTenant!26")
    e.initialize(DB, demo, admin_pw, tenant_pw)

if READY:
    initialize()

def encode(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")

def decode(raw):
    return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))

def token_for(uid):
    payload = encode(json.dumps({"sub": uid, "exp": int(time.time()) + 28800, "nonce": secrets.token_hex(8)},
                                separators=(",", ":")).encode())
    return payload + "." + encode(hmac.digest(SECRET.encode(), payload.encode(), "sha256"))

def authenticate(db, environ):
    try:
        scheme, token = environ.get("HTTP_AUTHORIZATION", "").split(" ", 1)
        payload, signature = token.split(".")
        expected = hmac.digest(SECRET.encode(), payload.encode(), "sha256")
        if scheme != "Bearer" or not hmac.compare_digest(decode(signature), expected):
            raise ValueError()
        claims = json.loads(decode(payload))
        if claims["exp"] <= time.time():
            raise ValueError()
        user = db.one("SELECT id,username,role,tenant_id FROM users WHERE id=?", (claims["sub"],))
        if not user:
            raise ValueError()
        return user
    except (ValueError, KeyError, TypeError, UnicodeError):
        raise e.Problem("Sign in to continue", 401)

def admin(user):
    if user["role"] != "admin":
        raise e.Problem("Administrator access required", 403)

def tenant_access(user, tid):
    if user["role"] != "admin" and user["tenant_id"] != tid:
        raise e.Problem("This resource belongs to another tenant", 403)

def public_user(user):
    return {k: user[k] for k in ("username", "role", "tenant_id")}

def parse_body(env):
    try:
        size = int(env.get("CONTENT_LENGTH") or 0)
        if size > 32768 or size < 0:
            raise e.Problem("Request body too large", 413)
        raw = env["wsgi.input"].read(size)
        data = json.loads(raw) if raw else {}
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except (ValueError, UnicodeError):
        raise e.Problem("Expected a JSON object")

def route(env):
    method, path = env["REQUEST_METHOD"], env.get("PATH_INFO", "/")
    if path == "/health" and method == "GET":
        with DB.transaction() as db:
            db.one("SELECT value FROM settings WHERE key='initialized'")
        return 200, {"status": "ok", "roll_no": os.environ.get("ROLL_NO", "unconfigured"),
                     "problem": 1, "commit": (os.environ.get("RENDER_GIT_COMMIT") or
                     os.environ.get("VERCEL_GIT_COMMIT_SHA") or os.environ.get("VERCEL_GIT_COMMIT_REF") or os.environ.get("GIT_COMMIT") or "local")[:7]}
    if path == "/api/public-config" and method == "GET":
        return 200, {"local_demo": not PROD and os.environ.get("DEMO_MODE", "true").lower() == "true"}
    if path == "/api/login" and method == "POST":
        data = parse_body(env)
        username, password = data.get("username"), data.get("password")
        if not isinstance(username, str) or not isinstance(password, str) or len(password) > 256 or len(username) > 80:
            raise e.Problem("Invalid username or password", 401)
        key = hashlib.sha256((username.lower() + "|" + env.get("REMOTE_ADDR", "")).encode()).hexdigest()
        failure = None
        with DB.transaction(write=True) as db:
            db.execute("CREATE TABLE IF NOT EXISTS login_attempts (key TEXT PRIMARY KEY, attempts INTEGER NOT NULL, until_ts DOUBLE PRECISION NOT NULL)")
            attempt = db.one("SELECT * FROM login_attempts WHERE key=?", (key,))
            now = time.time()
            if attempt and attempt["until_ts"] > now and attempt["attempts"] >= 10:
                failure = e.Problem("Too many attempts. Try again in five minutes.", 429)
            else:
                user = db.one("SELECT * FROM users WHERE username=?", (username,))
                # Hash a dummy password for unknown users to reduce account enumeration.
                stored = user["password_hash"] if user else e.password_hash("dummy-password")
                if not user or not e.verify_password(password, stored):
                    n = attempt["attempts"] + 1 if attempt and attempt["until_ts"] > now else 1
                    until = attempt["until_ts"] if attempt and attempt["until_ts"] > now else now + 300
                    db.execute("INSERT INTO login_attempts(key,attempts,until_ts) VALUES(?,?,?) ON CONFLICT(key) DO UPDATE SET attempts=excluded.attempts,until_ts=excluded.until_ts", (key, n, until))
                    failure = e.Problem("Invalid username or password", 401)
                else:
                    db.execute("DELETE FROM login_attempts WHERE key=?", (key,))
                    result = {"token": token_for(user["id"]), "user": public_user(user)}
        if failure:
            raise failure
        return 200, result
    if not path.startswith("/api/"):
        raise e.Problem("Not found", 404)
    write = method in ("POST", "PATCH", "DELETE") or path == "/api/overview"
    data = parse_body(env) if method in ("POST", "PATCH") else {}
    with DB.transaction(write=write) as db:
        user = authenticate(db, env)
        is_admin = user["role"] == "admin"
        tid = user["tenant_id"]
        if method == "GET" and path == "/api/me":
            return 200, public_user(user)
        if method == "GET" and path == "/api/config":
            return 200, e.CONFIG
        if method == "GET" and path == "/api/hosts":
            admin(user)
            return 200, e.hosts(db)
        if method == "GET" and path == "/api/overview":
            e.evaluate_groups(db)
            e.snapshot(db)
            vms = db.all("SELECT * FROM vms" + ("" if is_admin else " WHERE tenant_id=?") + " ORDER BY created DESC", () if is_admin else (tid,))
            tenants = db.all("SELECT * FROM tenants ORDER BY name") if is_admin else db.all("SELECT * FROM tenants WHERE id=?", (tid,))
            events = db.all("SELECT * FROM events" + ("" if is_admin else " WHERE tenant_id=?") + " ORDER BY ts DESC,id DESC LIMIT 12", () if is_admin else (tid,))
            groups = db.all("SELECT * FROM scale_groups" + ("" if is_admin else " WHERE tenant_id=?"), () if is_admin else (tid,))
            return 200, {"user": public_user(user), "hosts": e.hosts(db) if is_admin else [],
                         "vms": vms, "tenants": tenants, "events": events,
                         "groups": [e.group_stats(db, g) for g in groups],
                         "policy": e.setting(db, "policy") if is_admin else None}
        if method == "POST" and path == "/api/vms":
            if not is_admin:
                tenant_access(user, data.get("tenant_id", tid))
                data["tenant_id"] = tid
            return 201, e.create_vm(db, data)
        match = re.fullmatch(r"/api/vms/([a-f0-9]+)", path)
        if method == "PATCH" and match:
            vm = e.get_vm(db, match[1])
            tenant_access(user, vm["tenant_id"])
            if data.get("action") == "migrate":
                admin(user)
            return 200, e.action(db, vm, data.get("action"), data.get("target_host"))
        if method == "GET" and path == "/api/vms":
            return 200, db.all("SELECT * FROM vms" + ("" if is_admin else " WHERE tenant_id=?") + " ORDER BY created DESC", () if is_admin else (tid,))
        match = re.fullmatch(r"/api/tenants/([a-zA-Z0-9_-]+)/bill", path)
        if method == "GET" and match:
            tenant_access(user, match[1])
            return 200, e.bill(db, match[1])
        if method == "GET" and path == "/api/tenants":
            return 200, db.all("SELECT * FROM tenants ORDER BY name") if is_admin else db.all("SELECT * FROM tenants WHERE id=?", (tid,))
        if method == "POST" and path == "/api/tenants":
            admin(user)
            name, username, password = data.get("name", ""), data.get("username", ""), data.get("password", "")
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 64 or not isinstance(username, str) or not re.fullmatch(r"[a-z0-9_-]{3,32}", username) or not isinstance(password, str) or not 10 <= len(password) <= 128:
                raise e.Problem("Provide a name, a 3â€“32 character lowercase username and a 10â€“128 character password")
            if db.one("SELECT id FROM users WHERE username=?", (username,)):
                raise e.Problem("Username already exists", 409)
            ident = e.uid()
            db.execute("INSERT INTO tenants(id,name) VALUES(?,?)", (ident, name.strip()))
            db.execute("INSERT INTO users(id,username,password_hash,role,tenant_id) VALUES(?,?,?,?,?)",
                       (e.uid(), username, e.password_hash(password), "tenant", ident))
            e.event(db, "TENANT_CREATED", f"Tenant {name.strip()} created", tenant=ident)
            return 201, {"id": ident, "name": name.strip(), "username": username}
        if method == "PATCH" and path == "/api/policy":
            admin(user)
            if data.get("policy") not in ("best-fit", "first-fit"):
                raise e.Problem("Policy must be best-fit or first-fit")
            e.set_setting(db, "policy", data["policy"])
            e.event(db, "POLICY_CHANGED", f"Placement changed to {data['policy']}")
            return 200, {"policy": data["policy"]}
        if method == "POST" and path == "/api/consolidate":
            admin(user)
            return 200, e.consolidate(db)
        if method == "GET" and path == "/api/events":
            limit = min(200, max(1, int(parse_qs(env.get("QUERY_STRING", "")).get("limit", ["100"])[0])))
            return 200, db.all("SELECT * FROM events" + ("" if is_admin else " WHERE tenant_id=?") + " ORDER BY ts DESC,id DESC LIMIT ?", (limit,) if is_admin else (tid, limit))
        if method == "GET" and path == "/api/utilization":
            admin(user)
            return 200, db.all("SELECT * FROM snapshots ORDER BY ts DESC,host_id LIMIT 960")
        if method == "POST" and path == "/api/groups":
            admin(user)
            name, cpu, ram, image = e.validate_spec(data)
            threshold, maximum, demand = data.get("threshold"), data.get("max_vms"), data.get("demand")
            if type(threshold) is not int or not 1 <= threshold <= 99 or type(maximum) is not int or not 1 <= maximum <= 20 or type(demand) not in (int, float) or not 0 < demand <= 480:
                raise e.Problem("Use a threshold of 1â€“99%, a limit of 1â€“20 VMs and demand of 0â€“480 vCPU")
            tenant = data.get("tenant_id")
            ident = e.uid()
            # Create the initial instance in the same transaction.
            e.create_vm(db, {"name": name[:50] + "-1", "tenant_id": tenant, "vcpu": cpu, "ram": ram, "image": image}, ident)
            db.execute("INSERT INTO scale_groups(id,tenant_id,name,image,vcpu,ram,threshold,max_vms,enabled,demand,last_scale) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                       (ident, tenant, name, image, cpu, ram, threshold, maximum, 1, demand, time.time()))
            e.event(db, "GROUP_CREATED", f"Autoscaling group {name} created", tenant=tenant)
            return 201, {"id": ident}
        match = re.fullmatch(r"/api/groups/([a-f0-9]+)", path)
        if method == "PATCH" and match:
            admin(user)
            group = db.one("SELECT * FROM scale_groups WHERE id=?", (match[1],))
            if not group:
                raise e.Problem("Group not found", 404)
            if type(data.get("enabled")) is not bool:
                raise e.Problem("enabled must be a boolean")
            db.execute("UPDATE scale_groups SET enabled=? WHERE id=?", (int(data["enabled"]), match[1]))
            e.event(db, "GROUP_UPDATED", f"{group['name']} {'enabled' if data['enabled'] else 'paused'}", tenant=group["tenant_id"])
            return 200, {"enabled": data["enabled"]}
        if method == "POST" and path == "/api/groups/evaluate":
            admin(user)
            return 200, {"scaled": e.evaluate_groups(db)}
        raise e.Problem("Endpoint not found", 404)

def app(env, start_response):
    if not READY:
        body = json.dumps({"status": "setup_required", "message": "Configure DATABASE_URL, SESSION_SECRET and ADMIN_PASSWORD in the hosting environment."}).encode()
        start_response("503 Service Unavailable", [("Content-Type", "application/json"), ("Cache-Control", "no-store")])
        return [body]
    path = env.get("PATH_INFO", "/")
    origin = env.get("HTTP_ORIGIN", "")
    allowed = {s.strip().rstrip("/") for s in os.environ.get("FRONTEND_ORIGINS", "").split(",") if s.strip()}
    if not PROD:
        allowed.update({"http://localhost:8000", "http://127.0.0.1:8000"})
    headers = [("X-Content-Type-Options", "nosniff"), ("Cache-Control", "no-store")]
    if origin in allowed:
        headers += [("Access-Control-Allow-Origin", origin), ("Vary", "Origin"),
                    ("Access-Control-Allow-Headers", "Authorization, Content-Type"),
                    ("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")]
    if env["REQUEST_METHOD"] == "OPTIONS":
        start_response("204 No Content", headers)
        return [b""]
    if not path.startswith("/api/") and path != "/health" and env["REQUEST_METHOD"] == "GET":
        name = "index.html" if path == "/" else path.lstrip("/")
        file = (ROOT / "web" / name).resolve()
        if file.parent == (ROOT / "web").resolve() and file.is_file():
            headers.append(("Content-Type", mimetypes.guess_type(file.name)[0] or "application/octet-stream"))
            start_response("200 OK", headers)
            return [file.read_bytes()]
    try:
        status, result = route(env)
    except e.Problem as exc:
        status, result = exc.status, {"error": exc.message}
    except (ValueError, TypeError, KeyError):
        status, result = 400, {"error": "Invalid request parameters"}
    except Exception:
        import traceback
        traceback.print_exc()
        status, result = 500, {"error": "An internal error occurred"}
    labels = {200:"OK",201:"Created",400:"Bad Request",401:"Unauthorized",403:"Forbidden",404:"Not Found",
              409:"Conflict",413:"Payload Too Large",429:"Too Many Requests",500:"Internal Server Error"}
    headers.append(("Content-Type", "application/json; charset=utf-8"))
    start_response(f"{status} {labels.get(status, 'Error')}", headers)
    return [json.dumps(result, ensure_ascii=False).encode()]

if __name__ == "__main__":
    from socketserver import ThreadingMixIn
    from wsgiref.simple_server import WSGIServer, make_server
    class ThreadedServer(ThreadingMixIn, WSGIServer):
        daemon_threads = True
    port = int(os.environ.get("PORT", "8000"))
    print(f"NimbusLab running at http://localhost:{port}", flush=True)
    with make_server("0.0.0.0", port, app, server_class=ThreadedServer) as server:
        server.serve_forever()

