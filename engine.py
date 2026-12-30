"""Placement, lifecycle, metering and automation for the simulated IaaS pool."""
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from pathlib import Path
from database import Database, SCHEMA

CONFIG = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf-8-sig"))
IMAGES = {x["id"] for x in CONFIG["images"]}

class Problem(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status
        super().__init__(message)

def uid():
    return uuid.uuid4().hex

def password_hash(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310000).hex()
    return f"pbkdf2_sha256$310000${salt}${digest}"

def verify_password(password, stored):
    try:
        _, iterations, salt, expected = stored.split("$")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations)).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False

def event(db, kind, detail, vm=None, host=None, tenant=None, ts=None):
    db.execute("INSERT INTO events(id,ts,kind,vm_id,tenant_id,host_id,detail,vcpu,ram) VALUES(?,?,?,?,?,?,?,?,?)",
        (uid(), time.time() if ts is None else ts, kind, vm["id"] if vm else None,
         vm["tenant_id"] if vm else tenant, host or (vm["host_id"] if vm else None), detail,
         vm["vcpu"] if vm else 0, vm["ram"] if vm else 0))

def setting(db, key):
    return db.one("SELECT value FROM settings WHERE key=?", (key,))["value"]

def set_setting(db, key, value):
    db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))

def initialize(database, demo=False, admin_password=None, tenant_password=None):
    with database.transaction(write=True) as db:
        for sql in SCHEMA:
            db.execute(sql)
        if db.one("SELECT key FROM settings WHERE key='initialized'"):
            return
        set_setting(db, "policy", CONFIG["default_policy"])
        for i in range(1, CONFIG["hosts"] + 1):
            db.execute("INSERT INTO hosts(id,name,cores,ram,vcpu,powered) VALUES(?,?,?,?,?,?)",
                (f"host-{i}", f"Compute {i:02}", CONFIG["physical_cores"], CONFIG["ram_gb"],
                 int(CONFIG["physical_cores"] * CONFIG["cpu_overcommit"]), 1))
        for tid, name in [("cse-1", "CSE 1"), ("cse-2", "CSE 2"), ("aiml", "CSE AIML")]:
            db.execute("INSERT INTO tenants(id,name) VALUES(?,?)", (tid, name))
        if demo:
            if not admin_password or not tenant_password:
                raise RuntimeError("Demo initialization requires both account passwords")
            for username, role, tid, pw in [
                ("admin", "admin", None, admin_password),
                ("cse1", "tenant", "cse-1", tenant_password),
                ("cse2", "tenant", "cse-2", tenant_password),
                ("aiml", "tenant", "aiml", tenant_password)]:
                db.execute("INSERT INTO users(id,username,password_hash,role,tenant_id) VALUES(?,?,?,?,?)",
                    (uid(), username, password_hash(pw), role, tid))
            seed_demo(db)
        elif admin_password:
            db.execute("INSERT INTO users(id,username,password_hash,role,tenant_id) VALUES(?,?,?,?,?)",
                (uid(), "admin", password_hash(admin_password), "admin", None))
        else:
            raise RuntimeError("Set ADMIN_PASSWORD to initialize the admin account")
        set_setting(db, "initialized", "1")

def hosts(db):
    rows = db.all("""SELECT h.*, COALESCE(SUM(CASE WHEN v.status='Running' THEN v.vcpu ELSE 0 END),0) AS used_cpu,
        COALESCE(SUM(CASE WHEN v.status='Running' THEN v.ram ELSE 0 END),0) AS used_ram
        FROM hosts h LEFT JOIN vms v ON v.host_id=h.id GROUP BY h.id ORDER BY h.id""")
    for h in rows:
        h["free_cpu"] = h["vcpu"] - h["used_cpu"]
        h["free_ram"] = h["ram"] - h["used_ram"]
        h["cpu_pct"] = round(100 * h["used_cpu"] / h["vcpu"], 1)
        h["ram_pct"] = round(100 * h["used_ram"] / h["ram"], 1)
        h["powered"] = bool(h["powered"])
    return rows

def fits(h, cpu, ram):
    return h["free_cpu"] >= cpu and h["free_ram"] >= ram

def choose_host(db, cpu, ram, exclude=None):
    pool = [h for h in hosts(db) if h["id"] != exclude]
    candidates = [h for h in pool if fits(h, cpu, ram)]
    if not candidates:
        if not any(h["free_ram"] >= ram for h in pool):
            raise Problem(f"no host has {ram} GB free RAM", 409)
        if not any(h["free_cpu"] >= cpu for h in pool):
            raise Problem(f"no host has {cpu} free vCPU", 409)
        raise Problem(f"no host has both {cpu} free vCPU and {ram} GB free RAM", 409)
    # Keep powered hosts in use before waking another host.
    if any(h["powered"] for h in candidates):
        candidates = [h for h in candidates if h["powered"]]
    if setting(db, "policy") == "best-fit":
        candidates.sort(key=lambda h: ((h["free_cpu"] - cpu) / h["vcpu"] +
                                        (h["free_ram"] - ram) / h["ram"], h["id"]))
    return candidates[0]["id"]

def power_on(db, hid):
    h = db.one("SELECT powered FROM hosts WHERE id=?", (hid,))
    if not h["powered"]:
        db.execute("UPDATE hosts SET powered=1 WHERE id=?", (hid,))
        event(db, "HOST_ON", f"{hid} powered on", host=hid)

def validate_spec(data):
    name = str(data.get("name", "")).strip()
    if not name or len(name) > 64 or any(ord(c) < 32 for c in name):
        raise Problem("VM name must contain 1–64 printable characters")
    cpu, ram = data.get("vcpu"), data.get("ram")
    if type(cpu) is not int or cpu < 1 or cpu > 10000 or type(ram) is not int or ram < 1 or ram > 10000:
        raise Problem("vCPU and RAM must be positive whole numbers")
    if data.get("image") not in IMAGES:
        raise Problem("Choose an OS image from the catalogue")
    return name, cpu, ram, data["image"]

def create_vm(db, data, group_id=None, ts=None):
    name, cpu, ram, image = validate_spec(data)
    tid = data.get("tenant_id")
    if not db.one("SELECT id FROM tenants WHERE id=?", (tid,)):
        raise Problem("Unknown tenant")
    hid = choose_host(db, cpu, ram)
    power_on(db, hid)
    vm = dict(id=uid(), name=name, tenant_id=tid, host_id=hid, vcpu=cpu, ram=ram,
              image=image, status="Running", created=time.time() if ts is None else ts, group_id=group_id)
    db.execute("INSERT INTO vms(id,name,tenant_id,host_id,vcpu,ram,image,status,created,group_id) VALUES(?,?,?,?,?,?,?,?,?,?)",
        tuple(vm[k] for k in ("id","name","tenant_id","host_id","vcpu","ram","image","status","created","group_id")))
    event(db, "VM_CREATED", f"{name} created on {hid}", vm, ts=ts)
    event(db, "VM_STARTED", f"{name} started", vm, ts=ts)
    return vm

def get_vm(db, vid):
    vm = db.one("SELECT * FROM vms WHERE id=?", (vid,))
    if not vm:
        raise Problem("VM not found", 404)
    return vm

def migrate(db, vm, target):
    if vm["status"] != "Running":
        raise Problem("Only running VMs can be migrated", 409)
    if target == vm["host_id"]:
        raise Problem("Target is already the current host", 409)
    h = next((h for h in hosts(db) if h["id"] == target), None)
    if not h:
        raise Problem("Target host not found", 404)
    if not fits(h, vm["vcpu"], vm["ram"]):
        raise Problem(f"{target} has only {h['free_cpu']} free vCPU and {h['free_ram']} GB free RAM", 409)
    power_on(db, target)
    old = vm["host_id"]
    db.execute("UPDATE vms SET host_id=? WHERE id=?", (target, vm["id"]))
    vm["host_id"] = target
    event(db, "VM_MIGRATED", f"{vm['name']} moved from {old} to {target}", vm)
    return vm

def action(db, vm, operation, target=None):
    if operation == "migrate":
        return migrate(db, vm, target)
    status = vm["status"]
    if operation == "start":
        if status != "Stopped":
            raise Problem("Only stopped VMs can be started", 409)
        h = next(h for h in hosts(db) if h["id"] == vm["host_id"])
        if not fits(h, vm["vcpu"], vm["ram"]):
            old = vm["host_id"]
            new = choose_host(db, vm["vcpu"], vm["ram"])
            db.execute("UPDATE vms SET host_id=? WHERE id=?", (new, vm["id"]))
            vm["host_id"] = new
            event(db, "VM_RELOCATED", f"{vm['name']} relocated from {old} to {new} before restart", vm)
        power_on(db, vm["host_id"])
        db.execute("UPDATE vms SET status='Running' WHERE id=?", (vm["id"],))
        vm["status"] = "Running"
        event(db, "VM_STARTED", f"{vm['name']} started", vm)
    elif operation == "stop":
        if status != "Running":
            raise Problem("Only running VMs can be stopped", 409)
        db.execute("UPDATE vms SET status='Stopped' WHERE id=?", (vm["id"],))
        vm["status"] = "Stopped"
        event(db, "VM_STOPPED", f"{vm['name']} stopped", vm)
    elif operation == "terminate":
        if status == "Terminated":
            raise Problem("VM is already terminated", 409)
        if status == "Running":
            event(db, "VM_STOPPED", f"{vm['name']} stopped for termination", vm)
        db.execute("UPDATE vms SET status='Terminated' WHERE id=?", (vm["id"],))
        vm["status"] = "Terminated"
        event(db, "VM_TERMINATED", f"{vm['name']} terminated", vm)
    else:
        raise Problem("Unknown operation")
    return vm

def bill(db, tid, now=None):
    if not db.one("SELECT id FROM tenants WHERE id=?", (tid,)):
        raise Problem("Tenant not found", 404)
    now = time.time() if now is None else now
    rows = db.all("SELECT * FROM events WHERE tenant_id=? AND kind IN ('VM_STARTED','VM_STOPPED') ORDER BY ts,id", (tid,))
    running, seconds_cpu, seconds_ram, periods = {}, 0.0, 0.0, []
    def close(vid, end):
        nonlocal seconds_cpu, seconds_ram
        start = running.pop(vid)
        duration = max(0, end - start["ts"])
        seconds_cpu += duration * start["vcpu"]
        seconds_ram += duration * start["ram"]
        periods.append({"vm_id": vid, "start": start["ts"], "end": end,
                        "vcpu_hours": duration * start["vcpu"] / 3600,
                        "ram_gb_hours": duration * start["ram"] / 3600})
    for row in rows:
        if row["kind"] == "VM_STARTED" and row["vm_id"] not in running:
            running[row["vm_id"]] = row
        elif row["kind"] == "VM_STOPPED" and row["vm_id"] in running:
            close(row["vm_id"], row["ts"])
    for vid in list(running):
        close(vid, now)
    cpu_h, ram_h = seconds_cpu / 3600, seconds_ram / 3600
    cpu_cost = cpu_h * CONFIG["vcpu_hour_inr"]
    ram_cost = ram_h * CONFIG["ram_gb_hour_inr"]
    return {"tenant_id": tid, "vcpu_hours": round(cpu_h, 4), "ram_gb_hours": round(ram_h, 4),
            "cpu_cost": round(cpu_cost, 2), "ram_cost": round(ram_cost, 2),
            "total": round(cpu_cost + ram_cost, 2), "currency": "INR", "periods": periods}

def snapshot(db, now=None):
    now = time.time() if now is None else now
    latest = db.one("SELECT MAX(ts) AS ts FROM snapshots")["ts"]
    if latest is not None and now - latest < CONFIG["snapshot_interval_seconds"]:
        return
    for h in hosts(db):
        db.execute("INSERT INTO snapshots(id,ts,host_id,cpu_pct,ram_pct,powered) VALUES(?,?,?,?,?,?)",
            (uid(), now, h["id"], h["cpu_pct"] if h["powered"] else 0,
             h["ram_pct"] if h["powered"] else 0, int(h["powered"])))

def watts(pool):
    return sum(CONFIG["host_idle_watts"] + (CONFIG["host_peak_watts"] - CONFIG["host_idle_watts"]) *
               h["cpu_pct"] / 100 for h in pool if h["powered"])

def consolidate(db):
    before = hosts(db)
    running = db.all("SELECT * FROM vms WHERE status='Running' ORDER BY (vcpu + ram) DESC,id")
    # Plan using fresh capacity so the operation is atomic and can be rejected safely.
    plan = [dict(h, free_cpu=h["vcpu"], free_ram=h["ram"]) for h in before]
    assignments = []
    for vm in running:
        h = next((h for h in plan if fits(h, vm["vcpu"], vm["ram"])), None)
        if not h:
            raise Problem("Consolidation could not find a safe placement", 409)
        h["free_cpu"] -= vm["vcpu"]
        h["free_ram"] -= vm["ram"]
        assignments.append((vm, h["id"]))
    old_count = sum(h["powered"] for h in before)
    new_count = len({hid for _, hid in assignments})
    if new_count > old_count:
        raise Problem("Consolidation would power on more hosts; no changes made", 409)
    # Intermediate migrations can exceed capacity. Reassign the final placement in one
    # transaction after verifying the complete plan, representing simulated live moves.
    moved = 0
    for vm, hid in assignments:
        if vm["host_id"] != hid:
            power_on(db, hid)
            old = vm["host_id"]
            db.execute("UPDATE vms SET host_id=? WHERE id=?", (hid, vm["id"]))
            vm["host_id"] = hid
            event(db, "VM_MIGRATED", f"{vm['name']} moved from {old} to {hid} during consolidation", vm)
            moved += 1
    occupied = {hid for _, hid in assignments}
    for h in before:
        if h["id"] not in occupied and h["powered"]:
            db.execute("UPDATE hosts SET powered=0 WHERE id=?", (h["id"],))
            event(db, "HOST_OFF", f"{h['id']} powered off after consolidation", host=h["id"])
    after = hosts(db)
    result = {"migrations": moved, "hosts_before": old_count, "hosts_after": new_count,
              "watts_saved": round(max(0, watts(before) - watts(after)), 1)}
    event(db, "CONSOLIDATED", f"Pool consolidated: {old_count} to {new_count} active hosts")
    return result

def group_stats(db, group):
    count = db.one("SELECT COUNT(*) AS n FROM vms WHERE group_id=? AND status='Running'", (group["id"],))["n"]
    capacity = count * group["vcpu"]
    return dict(group, running=count, cpu_pct=round(min(100, group["demand"] / capacity * 100), 1) if capacity else 0)

def evaluate_groups(db, now=None):
    now = time.time() if now is None else now
    results = []
    for group in db.all("SELECT * FROM scale_groups WHERE enabled=1"):
        stats = group_stats(db, group)
        if stats["cpu_pct"] <= group["threshold"] or stats["running"] >= group["max_vms"]:
            continue
        if now - group["last_scale"] < CONFIG["autoscale_cooldown_seconds"]:
            continue
        try:
            vm = create_vm(db, {"name": f"{group['name'][:50]}-{uid()[:6]}", "tenant_id": group["tenant_id"],
                "vcpu": group["vcpu"], "ram": group["ram"], "image": group["image"]}, group["id"])
            db.execute("UPDATE scale_groups SET last_scale=? WHERE id=?", (now, group["id"]))
            event(db, "SCALE_OUT", f"{group['name']} added {vm['name']}", vm)
            results.append({"group_id": group["id"], "vm_id": vm["id"]})
        except Problem as exc:
            db.execute("UPDATE scale_groups SET last_scale=? WHERE id=?", (now, group["id"]))
            event(db, "SCALE_BLOCKED", f"{group['name']}: {exc.message}", tenant=group["tenant_id"])
    return results

def seed_demo(db):
    # Synthetic history is explicitly marked as demo data.
    now = time.time()
    samples = [
        ("python-lab", "cse-1", "host-1", 8, 12, "ubuntu", 5),
        ("data-studio", "aiml", "host-1", 6, 8, "debian", 4),
        ("networks-lab", "cse-2", "host-2", 8, 10, "rocky", 3),
        ("os-practice", "cse-1", "host-2", 4, 6, "fedora", 2),
        ("ml-sandbox", "aiml", "host-3", 6, 10, "ubuntu", 1),
        ("project-api", "cse-2", "host-3", 4, 6, "debian", 0.5)]
    for name, tid, hid, cpu, ram, image, hours in samples:
        vm = dict(id=uid(), name=name, tenant_id=tid, host_id=hid, vcpu=cpu, ram=ram,
                  image=image, status="Running", created=now-hours*3600, group_id=None)
        db.execute("INSERT INTO vms(id,name,tenant_id,host_id,vcpu,ram,image,status,created,group_id) VALUES(?,?,?,?,?,?,?,?,?,?)",
            tuple(vm[k] for k in ("id","name","tenant_id","host_id","vcpu","ram","image","status","created","group_id")))
        event(db, "VM_CREATED", f"{name} created on {hid}", vm, ts=vm["created"])
        event(db, "VM_STARTED", f"{name} started", vm, ts=vm["created"] + 0.01)
    # Historical samples represent the simulated startup workload.
    for i in range(12):
        ts = now - (12-i)*600
        for h in hosts(db):
            factor = 0.65 + ((i * 7 + int(h["id"][-1]) * 3) % 8) / 20
            db.execute("INSERT INTO snapshots(id,ts,host_id,cpu_pct,ram_pct,powered) VALUES(?,?,?,?,?,?)",
                (uid(), ts, h["id"], round(h["cpu_pct"]*factor,1), round(h["ram_pct"]*factor,1), 1))
    snapshot(db, now)
