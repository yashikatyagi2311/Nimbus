const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const root = path.resolve(__dirname, "..");
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, { innerHTML:"", textContent:"", className:"", addEventListener() {} });
  return elements.get(id);
}
const context = vm.createContext({
  window:{NIMBUS_API_BASE:""}, document:{getElementById:element,addEventListener(){},hidden:false},
  sessionStorage:{getItem(){return ""},setItem(){},removeItem(){}},
  fetch:async()=>({ok:true,json:async()=>({local_demo:true})}),
  setInterval(){},setTimeout(){},clearTimeout(){},console,
  cfg:JSON.parse(fs.readFileSync(path.join(root,"config.json"),"utf8").replace(/^\uFEFF/,"")),
  fixture:{
    user:{username:"admin",role:"admin"},policy:"best-fit",
    hosts:[{id:"host-1",name:"Compute 01",cores:16,vcpu:24,ram:32,used_cpu:2,used_ram:4,free_cpu:22,free_ram:28,cpu_pct:8.3,ram_pct:12.5,powered:true}],
    vms:[{id:"abc",name:"lab",tenant_id:"cse-1",host_id:"host-1",vcpu:2,ram:4,image:"ubuntu",status:"Running"}],
    tenants:[{id:"cse-1",name:"CSE 1"}],events:[{kind:"VM_STARTED",detail:"lab started",ts:1}],groups:[]
  }
});
vm.runInContext(fs.readFileSync(path.join(root,"web/app.js"),"utf8"),context);
setImmediate(()=>{
  assert.match(element("app").innerHTML,/Sign in/);
  vm.runInContext("state=fixture; config=cfg; heat=[];",context);
  for(const [page, expected] of Object.entries({overview:"Infrastructure overview",vms:"Virtual machines",billing:"Billing &amp; usage",automation:"Scaling groups",tenants:"Tenants",events:"Latest events"})){
    vm.runInContext("page="+JSON.stringify(page)+"; render();",context);
    assert.ok(element("app").innerHTML.includes(expected),page+" did not render");
  }
  vm.runInContext('state.user={username:"cse1",role:"tenant",tenant_id:"cse-1"}; page="overview"; render();',context);
  assert.match(element("app").innerHTML,/Tenant overview/);
  assert.ok(!element("app").innerHTML.includes('data-page="automation"'));
  console.log("UI smoke checks passed for login, six admin screens and tenant overview.");
});

