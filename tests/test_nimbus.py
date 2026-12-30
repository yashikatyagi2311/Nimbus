"""Run with: python -m unittest discover -s tests -v"""
import io
import json
import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# The API initializes on import. Keep test data outside the project database.
TEST_TMP = ROOT / ".test-tmp"
TEST_TMP.mkdir(exist_ok=True)
_boot = tempfile.TemporaryDirectory(dir=TEST_TMP)
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(_boot.name) / "boot.db").as_posix()
os.environ.pop("APP_ENV", None)
os.environ["DEMO_MODE"] = "false"
os.environ["ADMIN_PASSWORD"] = "TestAdminPassword!26"
import engine as e
from database import Database
import server

def request(method, path, data=None, token=None):
    body = json.dumps(data).encode() if data is not None else b""
    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": "",
           "CONTENT_LENGTH": str(len(body)), "wsgi.input": io.BytesIO(body), "REMOTE_ADDR": "test"}
    if token:
        env["HTTP_AUTHORIZATION"] = "Bearer " + token
    status = []
    result = b"".join(server.app(env, lambda s, h: status.append(s)))
    return int(status[0].split()[0]), json.loads(result)

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=TEST_TMP)
        self.db = Database("sqlite:///" + (Path(self.tmp.name) / "test.db").as_posix())
        e.initialize(self.db, admin_password="TestAdminPassword!26")
    def tearDown(self):
        self.tmp.cleanup()
    def spec(self, **kw):
        return dict({"name":"test-vm","tenant_id":"cse-1","vcpu":2,"ram":4,"image":"ubuntu"}, **kw)
    def test_config_and_placement(self):
        with self.db.transaction(write=True) as db:
            h = e.hosts(db)
            self.assertEqual(len(h), 4)
            self.assertEqual((h[0]["cores"], h[0]["vcpu"], h[0]["ram"]), (16,24,32))
            a = e.create_vm(db, self.spec())
            b = e.create_vm(db, self.spec(name="second"))
            self.assertEqual(a["host_id"], b["host_id"])
            e.set_setting(db, "policy", "first-fit")
            self.assertEqual(e.create_vm(db, self.spec())["host_id"], "host-1")
    def test_capacity_reason_and_restart(self):
        with self.db.transaction(write=True) as db:
            v = e.create_vm(db, self.spec(vcpu=24,ram=32))
            e.action(db,v,"stop")
            for _ in range(4):
                e.create_vm(db,self.spec(vcpu=24,ram=32))
            with self.assertRaisesRegex(e.Problem, "no host has 32 GB free RAM"):
                e.action(db,v,"start")
            with self.assertRaisesRegex(e.Problem, "no host has 12 GB free RAM"):
                e.create_vm(db,self.spec(ram=12))
    def test_restart_relocates(self):
        with self.db.transaction(write=True) as db:
            v = e.create_vm(db,self.spec(vcpu=12,ram=16))
            e.action(db,v,"stop")
            e.create_vm(db,self.spec(vcpu=24,ram=32))
            e.action(db,v,"start")
            self.assertEqual(v["host_id"],"host-2")
            self.assertTrue(db.one("SELECT id FROM events WHERE kind='VM_RELOCATED'"))
    def test_migration_and_capacity(self):
        with self.db.transaction(write=True) as db:
            v=e.create_vm(db,self.spec())
            e.action(db,v,"migrate","host-2")
            self.assertEqual(v["host_id"],"host-2")
            self.assertTrue(db.one("SELECT id FROM events WHERE kind='VM_MIGRATED'"))
            e.create_vm(db,self.spec(vcpu=24,ram=32))
            with self.assertRaises(e.Problem):
                e.action(db,v,"migrate","host-1")
    def test_billing_only_running_periods(self):
        with self.db.transaction(write=True) as db:
            with patch("engine.time.time",return_value=1000):
                v=e.create_vm(db,self.spec(vcpu=4,ram=8))
            with patch("engine.time.time",return_value=4600):
                e.action(db,v,"stop")
            with patch("engine.time.time",return_value=8200):
                e.action(db,v,"start")
            with patch("engine.time.time",return_value=11800):
                e.action(db,v,"terminate")
            bill=e.bill(db,"cse-1",now=15000)
            self.assertEqual((bill["vcpu_hours"],bill["ram_gb_hours"],bill["total"]),(8,16,32))
            self.assertEqual(len(bill["periods"]),2)
            self.assertEqual(e.bill(db,"cse-2",now=15000)["total"],0)
    def test_consolidation_and_energy(self):
        with self.db.transaction(write=True) as db:
            v=e.create_vm(db,self.spec())
            e.migrate(db,v,"host-3")
            result=e.consolidate(db)
            self.assertEqual(result["hosts_after"],1)
            self.assertGreater(result["watts_saved"],0)
            self.assertEqual(sum(h["powered"] for h in e.hosts(db)),1)
            self.assertTrue(db.one("SELECT id FROM events WHERE kind='HOST_OFF'"))
    def test_scaling_and_cooldown(self):
        with self.db.transaction(write=True) as db:
            e.create_vm(db,self.spec(),group_id="group1")
            db.execute("INSERT INTO scale_groups(id,tenant_id,name,image,vcpu,ram,threshold,max_vms,enabled,demand,last_scale) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                       ("group1","cse-1","lab","ubuntu",2,4,70,4,1,2,0))
            self.assertEqual(len(e.evaluate_groups(db,1000)),1)
            self.assertEqual(len(e.evaluate_groups(db,1001)),0)
    def test_concurrent_placement_never_overcommits_ram(self):
        def attempt(i):
            try:
                with self.db.transaction(write=True) as db:
                    e.create_vm(db,self.spec(name="vm-"+str(i),vcpu=1,ram=32))
                return 1
            except e.Problem:
                return 0
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(pool.map(attempt,range(12))),4)
        with self.db.transaction() as db:
            self.assertTrue(all(h["used_ram"] <= h["ram"] for h in e.hosts(db)))
    def test_persistence(self):
        with self.db.transaction(write=True) as db:
            v=e.create_vm(db,self.spec())
        reopened=Database(self.db.url)
        e.initialize(reopened,admin_password="ignored")
        with reopened.transaction() as db:
            self.assertEqual(e.get_vm(db,v["id"])["name"],"test-vm")

class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=TEST_TMP)
        self.old=server.DB
        server.DB=Database("sqlite:///"+(Path(self.tmp.name)/"api.db").as_posix())
        e.initialize(server.DB,True,"AdminPassword!26","TenantPassword!26")
    def tearDown(self):
        server.DB=self.old
        self.tmp.cleanup()
    def login(self,user,password):
        status,data=request("POST","/api/login",{"username":user,"password":password})
        self.assertEqual(status,200)
        return data["token"]
    def test_health_auth_isolation(self):
        self.assertEqual(request("GET","/health")[0],200)
        self.assertEqual(request("GET","/api/vms")[0],401)
        t=self.login("cse1","TenantPassword!26")
        status,vms=request("GET","/api/vms",token=t)
        self.assertEqual(status,200)
        self.assertTrue(all(v["tenant_id"]=="cse-1" for v in vms))
        self.assertEqual(request("GET","/api/tenants/cse-2/bill",token=t)[0],403)
        self.assertEqual(request("GET","/api/hosts",token=t)[0],403)
        self.assertEqual(request("PATCH","/api/vms/"+vms[0]["id"],{"action":"migrate","target_host":"host-4"},t)[0],403)
        self.assertEqual(request("POST","/api/vms",{"name":"bad","tenant_id":"cse-2","vcpu":1,"ram":1,"image":"ubuntu"},t)[0],403)
    def test_admin_workflow(self):
        t=self.login("admin","AdminPassword!26")
        status,v=request("POST","/api/vms",{"name":"new","tenant_id":"cse-1","vcpu":2,"ram":4,"image":"ubuntu"},t)
        self.assertEqual(status,201)
        self.assertEqual(request("PATCH","/api/vms/"+v["id"],{"action":"stop"},t)[0],200)
        self.assertEqual(request("PATCH","/api/vms/"+v["id"],{"action":"start"},t)[0],200)
        self.assertEqual(request("PATCH","/api/policy",{"policy":"first-fit"},t)[0],200)
        self.assertEqual(request("GET","/api/overview",token=t)[1]["policy"],"first-fit")
    def test_bad_login_and_invalid_spec(self):
        self.assertEqual(request("POST","/api/login",{"username":"admin","password":"wrong"})[0],401)
        t=self.login("admin","AdminPassword!26")
        self.assertEqual(request("POST","/api/vms",{"name":"x","tenant_id":"cse-1","vcpu":-1,"ram":1,"image":"ubuntu"},t)[0],400)
        self.assertEqual(request("GET","/api/me",token=t+"x")[0],401)
    def test_tenant_provisioning(self):
        t=self.login("admin","AdminPassword!26")
        status,tenant=request("POST","/api/tenants",{"name":"CSE DS","username":"ds1","password":"NewTenantPassword!26"},t)
        self.assertEqual(status,201)
        login=self.login("ds1","NewTenantPassword!26")
        self.assertEqual(request("GET","/api/me",token=login)[1]["tenant_id"],tenant["id"])

if __name__=="__main__":
    unittest.main()

