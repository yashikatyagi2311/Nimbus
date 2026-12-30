"use strict";
const icons = {
 cloud:'<path d="M6 18h11a4 4 0 0 0 .7-7.94A6 6 0 0 0 6.2 8.5 4.8 4.8 0 0 0 6 18Z"/>',
 grid:'<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
 server:'<rect x="3" y="3" width="18" height="8" rx="2"/><rect x="3" y="13" width="18" height="8" rx="2"/><path d="M7 7h.1M7 17h.1M11 7h6M11 17h6"/>',
 vm:'<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
 bill:'<path d="M6 3h12v18l-3-2-3 2-3-2-3 2Z"/><path d="M9 8h6M9 12h6"/>',
 scale:'<path d="M4 17 10 11l4 4 6-9M15 6h5v5"/><path d="M4 21h16"/>',
 log:'<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/>',
 users:'<circle cx="9" cy="8" r="3"/><path d="M3 20v-2a6 6 0 0 1 12 0v2M16 5a3 3 0 0 1 0 6M17 14a5 5 0 0 1 4 5v1"/>',
 cpu:'<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3"/>',
 ram:'<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 9v5m4-5v5m4-5v5m4-5v5M6 18v3m6-3v3m6-3v3"/>',
 plus:'<path d="M12 5v14M5 12h14"/>',
 logout:'<path d="M10 4H5v16h5M13 8l4 4-4 4M8 12h9"/>',
 bolt:'<path d="m13 2-9 12h7l-1 8 10-13h-8Z"/>',
 clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
 close:'<path d="m6 6 12 12M18 6 6 18"/>',
 arrow:'<path d="m9 18 6-6-6-6"/>',
 move:'<path d="M3 8h16m-4-4 4 4-4 4M21 16H5m4-4-4 4 4 4"/>',
 play:'<path d="m8 5 11 7-11 7Z"/>',
 stop:'<rect x="6" y="6" width="12" height="12" rx="2"/>',
 layers:'<path d="m12 3 9 5-9 5-9-5Zm-9 9 9 5 9-5M3 16l9 5 9-5"/>'
};
function icon(name){return '<svg viewBox="0 0 24 24" aria-hidden="true">'+(icons[name]||icons.grid)+'</svg>'}
function esc(x){return String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
const base=(window.NIMBUS_API_BASE||"").replace(/\/$/,"");
const app=document.getElementById("app"), modal=document.getElementById("modal-root");
let token=sessionStorage.getItem("nimbus-token")||"", config=null, state=null, page="overview", heat=[], events=[], billData=null, selectedTenant="", localDemo=false, toastTimer, search="", statusFilter="All";
const pages={overview:["Overview","grid"],vms:["Virtual machines","vm"],billing:["Billing & usage","bill"],automation:["Automation","scale"],tenants:["Tenants","users"],events:["Event log","log"]};
async function api(path,method="GET",data){
 const headers={}; if(token)headers.Authorization="Bearer "+token;
 if(data!==undefined)headers["Content-Type"]="application/json";
 const r=await fetch(base+path,{method,headers,body:data===undefined?undefined:JSON.stringify(data)});
 let result; try{result=await r.json()}catch{throw Error("The API returned an unreadable response. Check the backend URL.")}
 if(!r.ok){if(r.status===401&&path!=="/api/login"){signout()}throw Error(result.error||"Request failed")}
 return result;
}
function toast(msg,error=false){
 const el=document.getElementById("toast");el.className="toast-visible"+(error?" toast-error":"");el.textContent=msg;
 clearTimeout(toastTimer);toastTimer=setTimeout(()=>{el.className="";el.textContent=""},4200);
}
function brand(){return '<div class="brand"><div class="brand-mark">'+icon("cloud")+'</div><div><strong>NimbusLab</strong><small>Cloud console</small></div></div>'}
function loginScreen(){
 closeModal();
 app.innerHTML='<div class="login-page"><section class="login-visual">'+brand()+
 '<div class="eyebrow" style="color:#a3b8ed;margin-bottom:14px">Infrastructure workspace</div><h1>Your cloud lab, in one console.</h1><p>Provision virtual machines, manage shared compute and track usage across your lab tenants.</p>'+
 '<svg class="illustration" viewBox="0 0 420 210" aria-hidden="true"><defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="#6386ff"/><stop offset="1" stop-color="#304fa6"/></linearGradient></defs><g fill="none" stroke="#5473bb" stroke-width="1.5"><path d="M210 66v34M65 136l145-36 145 36M160 162l50-62 50 62" stroke-dasharray="5 5"/></g><g fill="url(#g)" stroke="#829dff" stroke-width="1.5"><rect x="150" y="12" width="120" height="52" rx="12"/><rect x="20" y="132" width="90" height="55" rx="10"/><rect x="117" y="156" width="90" height="45" rx="10"/><rect x="215" y="156" width="90" height="45" rx="10"/><rect x="310" y="132" width="90" height="55" rx="10"/></g><g fill="none" stroke="#d2dfff" stroke-width="2"><path d="M184 44h49a10 10 0 0 0 0-20 17 17 0 0 0-32 0 12 12 0 0 0-17 20Z"/><path d="M35 149h60m-60 10h60m-60 10h60M132 170h60m-60 10h60M230 170h60m-60 10h60M325 149h60m-60 10h60m-60 10h60"/></g></svg></section>'+
 '<section class="login-form-wrap"><form class="login-form" id="login-form"><div class="eyebrow">Secure workspace</div><h2>Sign in</h2><p>Use your administrator or tenant account to access the console.</p>'+
 '<label>Username<input name="username" autocomplete="username" required placeholder="Enter username"></label><label>Password<input name="password" type="password" autocomplete="current-password" required placeholder="Enter password"></label>'+
 '<div class="form-error" id="login-error" role="alert"></div><button class="btn primary" type="submit">Sign in '+icon("arrow")+'</button>'+
 (localDemo?'<div class="demo-actions"><small>Local demo accounts</small><button type="button" class="btn" data-demo="admin">Explore as administrator</button><button type="button" class="btn" data-demo="cse1">Explore as CSE 1 tenant</button></div>':'')+
 '</form></section></div>';
 document.getElementById("login-form").addEventListener("submit",async ev=>{
  ev.preventDefault();const f=new FormData(ev.target);
  await signIn(f.get("username"),f.get("password"));
 });
}
async function signIn(username,password){
 try{
  const r=await api("/api/login","POST",{username,password});token=r.token;sessionStorage.setItem("nimbus-token",token);
  page="overview";await refresh();
 }catch(err){const el=document.getElementById("login-error");if(el)el.textContent=err.message;else toast(err.message,true)}
}
function signout(){token="";sessionStorage.removeItem("nimbus-token");state=null;page="overview";loginScreen()}
function isAdmin(){return state?.user.role==="admin"}
async function refresh(){
 const results=await Promise.all([api("/api/config"),api("/api/overview")]);config=results[0];state=results[1];
 if(!isAdmin()&&["automation","tenants"].includes(page))page="overview";
 if(isAdmin()&&page==="overview")heat=await api("/api/utilization");
 if(page==="events")events=await api("/api/events");
 if(page==="billing"){
  selectedTenant=state.tenants.some(t=>t.id===selectedTenant)?selectedTenant:state.tenants[0]?.id;
  billData=selectedTenant?await api("/api/tenants/"+selectedTenant+"/bill"):null;
 }
 render();
}
function title(head,sub,buttons=""){
 return '<div class="page-head"><div><div class="eyebrow">Cloud workspace</div><h1>'+esc(head)+'</h1><p>'+esc(sub)+'</p></div><div class="actions">'+buttons+'</div></div>';
}
function button(label,action,ico,cls=""){return '<button class="btn '+cls+'" data-action="'+action+'">'+(ico?icon(ico):'')+esc(label)+'</button>'}
function render(){
 if(!state)return;
 const nav=Object.entries(pages).filter(([k])=>isAdmin()||!["automation","tenants"].includes(k)).map(([k,[label,ico]])=>
 '<button data-page="'+k+'" class="'+(page===k?'active':'')+'">'+icon(ico)+esc(label)+'</button>').join("");
 app.innerHTML='<div class="shell"><aside class="sidebar">'+brand()+'<div class="nav-label">Workspace</div><nav class="nav" aria-label="Main navigation">'+nav+'</nav>'+
 '<div class="side-bottom"><div class="cluster"><div class="eyebrow">Environment</div><div class="cluster-line"><span class="dot"></span>Console connected</div></div><div class="side-foot">NimbusLab · IaaS simulator</div></div></aside>'+
 '<main class="main"><header class="topbar"><div class="crumb">Workspace '+icon("arrow")+' <b>'+esc(pages[page][0])+'</b></div><div class="account"><div class="avatar">'+esc(state.user.username.slice(0,2).toUpperCase())+'</div><div class="account-name">'+esc(state.user.username)+'<small>'+esc(state.user.role)+'</small></div><button class="icon-btn" data-action="signout" title="Sign out" aria-label="Sign out">'+icon("logout")+'</button></div></header>'+
 '<div class="content">'+({overview:overviewPage,vms:vmsPage,billing:billingPage,automation:automationPage,tenants:tenantsPage,events:eventsPage}[page])()+'</div></main></div>';
}
function stat(label,value,note,ico,color){
 return '<div class="stat"><div class="stat-top"><span class="stat-label">'+esc(label)+'</span><span class="tile-icon '+color+'">'+icon(ico)+'</span></div><div class="stat-value">'+value+'</div><div class="stat-note">'+esc(note)+'</div></div>';
}
function overviewPage(){
 const running=state.vms.filter(v=>v.status==="Running"), stopped=state.vms.filter(v=>v.status==="Stopped");
 const cpu=running.reduce((n,v)=>n+v.vcpu,0),ram=running.reduce((n,v)=>n+v.ram,0);
 const totalCpu=state.hosts.reduce((n,h)=>n+h.vcpu,0),totalRam=state.hosts.reduce((n,h)=>n+h.ram,0);
 const cards=isAdmin()?[
 stat("Active hosts",state.hosts.filter(h=>h.powered).length+' <span>/ '+state.hosts.length+'</span>',"Physical compute pool","server",""),
 stat("Running VMs",running.length,stopped.length+" stopped","vm","teal"),
 stat("vCPU allocated",cpu+' <span>/ '+totalCpu+'</span>',Math.round(cpu/totalCpu*100)+"% of virtual capacity","cpu",""),
 stat("RAM allocated",ram+' <span>/ '+totalRam+' GB</span>',Math.round(ram/totalRam*100)+"% of physical memory","ram","purple")
 ]:[
 stat("Running VMs",running.length,"Currently active","vm","teal"),stat("Stopped VMs",stopped.length,"Resources released","stop","amber"),
 stat("vCPU allocated",cpu,"Across running VMs","cpu",""),stat("RAM allocated",ram+' <span>GB</span>',"Across running VMs","ram","purple")];
 return title(isAdmin()?"Infrastructure overview":"Tenant overview","Monitor your virtual infrastructure and resource allocation.",button("Create VM","create-vm","plus","primary"))+
 '<div class="stats">'+cards.join("")+'</div>'+
 (isAdmin()?'<div class="section-head"><div><h2>Host pool</h2><p>Physical capacity and live resource reservations</p></div><div class="actions"><span class="live-pill"><span class="dot"></span> Live</span><select id="policy" aria-label="Placement policy"><option value="best-fit" '+(state.policy==="best-fit"?"selected":"")+'>Best-Fit</option><option value="first-fit" '+(state.policy==="first-fit"?"selected":"")+'>First-Fit</option></select></div></div>'+
 '<div class="host-grid">'+state.hosts.map(hostCard).join("")+'</div>':'')+
 '<div class="lower-grid"><section class="panel"><div class="panel-head"><div><h2>Recent activity</h2><p>Latest lifecycle and platform events</p></div><button class="link-btn" data-page="events">View log →</button></div><div class="activity">'+
 (state.events.length?state.events.slice(0,5).map(activityRow).join(""):'<div class="empty">No events yet.</div>')+'</div></section>'+
 (isAdmin()?'<section class="panel"><div class="panel-head"><div><h2>Utilization history</h2><p>CPU reservation by host</p></div>'+icon("grid")+'</div>'+heatmap()+'</section>':
 '<section class="panel"><div class="panel-head"><div><h2>Your workspace</h2><p>Tenant resource controls</p></div></div><div class="detail-card">'+button("View virtual machines","go-vms","vm")+ ' '+button("View bill","go-billing","bill")+'</div></section>')+'</div>';
}
function meter(label,used,total,percent,cls){
 return '<div class="meter"><div class="meter-line"><span>'+label+'</span><b>'+used+' / '+total+'</b></div><div class="track"><div class="fill '+cls+'" style="width:'+Math.min(100,percent)+'%"></div></div></div>';
}
function hostCard(h){
 return '<article class="host-card"><div class="host-top"><span class="server-icon">'+icon("server")+'</span><span class="badge '+(h.powered?'running':'off')+'">'+(h.powered?'Online':'Powered off')+'</span></div>'+
 '<h3>'+esc(h.name)+'</h3><div class="host-sub">'+h.cores+' cores · '+h.vcpu+' vCPU · '+h.ram+' GB RAM</div>'+
 meter("vCPU",h.used_cpu,h.vcpu,h.cpu_pct,"")+meter("RAM (GB)",h.used_ram,h.ram,h.ram_pct,"ram")+
 '<div class="host-foot">'+h.free_cpu+' vCPU free · '+h.free_ram+' GB free</div></article>';
}
function activityRow(ev){
 const ico=ev.kind.includes("MIGRAT")?"move":ev.kind.includes("START")?"play":ev.kind.includes("STOP")?"stop":ev.kind.includes("HOST")?"server":"log";
 return '<div class="activity-row"><span class="event-icon">'+icon(ico)+'</span><div class="event-text"><b>'+esc(ev.detail)+'</b><small>'+esc(ev.kind.replaceAll("_"," ").toLowerCase())+'</small></div><span class="event-time">'+ago(ev.ts)+'</span></div>';
}
function ago(ts){const s=Math.max(0,Math.floor(Date.now()/1000-ts));return s<60?"Just now":s<3600?Math.floor(s/60)+"m ago":s<86400?Math.floor(s/3600)+"h ago":Math.floor(s/86400)+"d ago"}
function date(ts){return new Date(ts*1000).toLocaleString()}
function heatmap(){
 const times=[...new Set(heat.map(x=>x.ts))].sort((a,b)=>b-a).slice(0,12).reverse();
 const colors=["#edf0f5","#dce7ff","#b7cbff","#89a8fa","#5c82ed","#315dea"];
 const rows=state.hosts.map(h=>'<div class="heat-row"><span class="heat-name">'+esc(h.name.replace("Compute","CPU"))+'</span>'+
 Array.from({length:12-times.length},()=>'<span class="heat-cell"></span>').join("")+
 times.map(t=>{const v=heat.find(x=>x.host_id===h.id&&x.ts===t);return '<span class="heat-cell" title="'+esc(h.name+" · "+date(t)+" · "+(v?v.cpu_pct+"%":"No sample"))+'" style="background:'+colors[v?Math.min(5,Math.ceil(v.cpu_pct/20)):0]+'"></span>'}).join("")+'</div>').join("");
 return '<div class="heat">'+rows+'<div class="heat-axis"><span>Earlier</span><span>Latest</span></div><div class="heat-legend">Low '+colors.map(c=>'<span class="legend-box" style="background:'+c+'"></span>').join("")+' High</div></div>';
}

function vmRows(){
 const names=Object.fromEntries(state.tenants.map(t=>[t.id,t.name]));
 const list=state.vms.filter(v=>(statusFilter==="All"||v.status===statusFilter)&&
  (v.name+" "+(names[v.tenant_id]||"")+" "+v.image).toLowerCase().includes(search.toLowerCase()));
 if(!list.length)return '<tr><td colspan="6" class="empty">No virtual machines match your filters.</td></tr>';
 return list.map(v=>'<tr><td><b>'+esc(v.name)+'</b><span class="subtext">'+esc(v.image)+'</span></td><td>'+esc(names[v.tenant_id]||v.tenant_id)+'</td><td>'+v.vcpu+' vCPU · '+v.ram+' GB</td><td>'+esc(v.host_id)+'</td><td><span class="badge '+v.status.toLowerCase()+'">'+esc(v.status)+'</span></td><td><div class="row-actions">'+
 (v.status==="Running"?'<button class="btn small" data-action="stop-vm" data-id="'+v.id+'">Stop</button>'+(isAdmin()?'<button class="btn small" data-action="migrate-vm" data-id="'+v.id+'">Migrate</button>':''):
 v.status==="Stopped"?'<button class="btn small" data-action="start-vm" data-id="'+v.id+'">Start</button>':'')+
 (v.status!=="Terminated"?'<button class="btn small danger" data-action="terminate-vm" data-id="'+v.id+'">Terminate</button>':'')+'</div></td></tr>').join("");
}
function vmsPage(){
 return title("Virtual machines","Provision and manage the lifecycle of lab instances.",button("Create VM","create-vm","plus","primary"))+
 '<section class="panel"><div class="filterbar"><input id="vm-search" placeholder="Search machines" aria-label="Search machines" value="'+esc(search)+'"><select id="vm-status" aria-label="Filter by status">'+
 ["All","Running","Stopped","Terminated"].map(s=>'<option '+(s===statusFilter?'selected':'')+'>'+s+'</option>').join("")+'</select></div>'+
 '<div class="table-wrap"><table><thead><tr><th>Machine</th><th>Tenant</th><th>Resources</th><th>Host</th><th>Status</th><th>Actions</th></tr></thead><tbody id="vm-rows">'+vmRows()+'</tbody></table></div></section>';
}
function billingPage(){
 const b=billData;
 return title("Billing & usage","Metered running time, calculated from lifecycle events.")+
 '<div class="filterbar" style="padding:0 0 18px"><label for="bill-tenant" class="stat-label">Tenant</label><select id="bill-tenant">'+
 state.tenants.map(t=>'<option value="'+esc(t.id)+'" '+(t.id===selectedTenant?'selected':'')+'>'+esc(t.name)+'</option>').join("")+'</select></div>'+
 (b?'<div class="stats">'+stat("Estimated bill","₹"+b.total.toFixed(2),"Simulated charges","bill","")+
 stat("vCPU hours",b.vcpu_hours,"₹"+config.vcpu_hour_inr+" per vCPU-hour","cpu","")+
 stat("RAM GB-hours",b.ram_gb_hours,"₹"+config.ram_gb_hour_inr+" per GB-hour","ram","purple")+
 stat("Running periods",b.periods.length,"From start and stop events","clock","teal")+'</div>'+
 '<section class="panel"><div class="panel-head"><div><h2>Usage periods</h2><p>All times shown in your local timezone</p></div></div><div class="table-wrap"><table><thead><tr><th>VM</th><th>Start</th><th>End</th><th>vCPU h</th><th>GB h</th></tr></thead><tbody>'+
 b.periods.map(p=>'<tr><td>'+esc(state.vms.find(v=>v.id===p.vm_id)?.name||p.vm_id.slice(0,8))+'</td><td>'+esc(date(p.start))+'</td><td>'+esc(date(p.end))+'</td><td>'+p.vcpu_hours.toFixed(3)+'</td><td>'+p.ram_gb_hours.toFixed(3)+'</td></tr>').join("")+
 '</tbody></table></div></section>':'<div class="empty">No tenant selected.</div>');
}
function automationPage(){
 return title("Automation","Manage pool efficiency and workload-driven scaling.",button("Consolidate hosts","consolidate","layers")+button("New scaling group","create-group","plus","primary"))+
 '<div class="notice">Consolidation packs running VMs and powers off empty hosts. Energy savings use a simulated wattage model. Scaling evaluates on console refresh and uses configured workload demand.</div>'+
 '<div class="section-head"><div><h2>Scaling groups</h2><p>Template-based scale-out with a cooldown</p></div>'+button("Evaluate now","evaluate","scale","small")+'</div>'+
 '<div class="cards">'+(state.groups.length?state.groups.map(g=>'<article class="panel detail-card"><div class="host-top"><h3>'+esc(g.name)+'</h3><span class="badge '+(g.enabled?'running':'off')+'">'+(g.enabled?'Enabled':'Paused')+'</span></div>'+
 '<p>'+g.running+' / '+g.max_vms+' instances · '+g.vcpu+' vCPU · '+g.ram+' GB per VM</p>'+
 meter("Demand / capacity",g.cpu_pct+"%","Threshold "+g.threshold+"%",g.cpu_pct,"")+
 '<div class="actions"><button class="btn small" data-action="toggle-group" data-id="'+g.id+'">'+(g.enabled?'Pause':'Enable')+'</button></div></article>').join(""):'<div class="panel empty">No scaling groups yet. Create one to try automatic scale-out.</div>')+'</div>';
}
function tenantsPage(){
 return title("Tenants","Provision isolated workspaces and tenant sign-in accounts.",button("Add tenant","create-tenant","plus","primary"))+
 '<section class="panel"><div class="table-wrap"><table><thead><tr><th>Tenant</th><th>VMs</th><th>Running</th><th>Billing</th></tr></thead><tbody>'+
 state.tenants.map(t=>'<tr><td><b>'+esc(t.name)+'</b><span class="subtext">'+esc(t.id)+'</span></td><td>'+state.vms.filter(v=>v.tenant_id===t.id).length+'</td><td>'+state.vms.filter(v=>v.tenant_id===t.id&&v.status==="Running").length+'</td><td><button class="btn small" data-action="tenant-bill" data-id="'+esc(t.id)+'">View bill</button></td></tr>').join("")+
 '</tbody></table></div></section>';
}
function eventsPage(){
 return title("Event log","Audit lifecycle, placement and automation events.")+
 '<section class="panel"><div class="panel-head"><div><h2>Latest events</h2><p>Up to 100 records</p></div>'+button("Refresh","refresh","clock","small")+'</div><div class="table-wrap"><table><thead><tr><th>Time</th><th>Event</th><th>Details</th></tr></thead><tbody>'+
 events.map(ev=>'<tr><td>'+esc(date(ev.ts))+'</td><td><b>'+esc(ev.kind)+'</b></td><td>'+esc(ev.detail)+'</td></tr>').join("")+
 (events.length?'':'<tr><td colspan="3" class="empty">No events yet.</td></tr>')+'</tbody></table></div></section>';
}
function closeModal(){modal.innerHTML=""}
function dialog(heading,fields,submit,label="Save"){
 modal.innerHTML='<div class="overlay"><section class="dialog" role="dialog" aria-modal="true" aria-label="'+esc(heading)+'"><div class="dialog-head"><h2>'+esc(heading)+'</h2><button class="icon-btn" data-action="close-modal" aria-label="Close">'+icon("close")+'</button></div>'+
 '<form id="dialog-form"><div class="form-grid">'+fields+'</div><div id="dialog-error" class="form-error" role="alert"></div><div class="dialog-actions"><button type="button" class="btn" data-action="close-modal">Cancel</button><button class="btn primary" type="submit">'+esc(label)+'</button></div></form></section></div>';
 const form=document.getElementById("dialog-form");
 form.addEventListener("submit",async ev=>{
  ev.preventDefault();const btn=form.querySelector('[type="submit"]');btn.disabled=true;
  try{await submit(Object.fromEntries(new FormData(form)));closeModal();await refresh()}
  catch(err){const el=document.getElementById("dialog-error");if(el)el.textContent=err.message;else toast(err.message,true)}
  finally{btn.disabled=false}
 });
 form.querySelector("input,select,button")?.focus();
}
function field(label,name,type,value="",attrs="",full=false){
 return '<label class="'+(full?'full':'')+'">'+esc(label)+'<input name="'+name+'" type="'+type+'" value="'+esc(value)+'" '+attrs+' required></label>';
}
function selectField(label,name,options,full=false){
 return '<label class="'+(full?'full':'')+'">'+esc(label)+'<select name="'+name+'" required>'+options.map(([v,n])=>'<option value="'+esc(v)+'">'+esc(n)+'</option>').join("")+'</select></label>';
}
function specFields(group=false){
 return field(group?"Group name":"VM name","name","text","",'maxlength="64" placeholder="e.g. python-lab"',true)+
 (isAdmin()?selectField("Tenant","tenant_id",state.tenants.map(t=>[t.id,t.name]),true):"")+
 field("vCPU","vcpu","number",2,'min="1" max="10000" step="1"')+
 field("RAM (GB)","ram","number",4,'min="1" max="10000" step="1"')+
 selectField("OS image","image",config.images.map(i=>[i.id,i.name]),true);
}
function numeric(f){return {...f,vcpu:Number(f.vcpu),ram:Number(f.ram)}}
function createVM(){
 dialog("Create virtual machine",specFields(),async f=>{await api("/api/vms","POST",numeric(f));toast("Virtual machine created")},"Create VM");
}
function createGroup(){
 dialog("New scaling group",specFields(true)+field("CPU threshold (%)","threshold","number",70,'min="1" max="99"')+
 field("Maximum VMs","max_vms","number",4,'min="1" max="20"')+
 field("Simulated demand (vCPU)","demand","number",3,'min="0.1" max="480" step="0.1"',true),
 async f=>{await api("/api/groups","POST",{...numeric(f),threshold:Number(f.threshold),max_vms:Number(f.max_vms),demand:Number(f.demand)});toast("Scaling group created")},"Create group");
}
async function vmAction(id,action){
 await api("/api/vms/"+id,"PATCH",{action});toast("VM "+action+" operation completed");await refresh();
}
function migrateDialog(id){
 const vm=state.vms.find(v=>v.id===id);
 const targets=state.hosts.filter(h=>h.id!==vm.host_id);
 dialog("Migrate "+vm.name,selectField("Target host","target",targets.map(h=>[h.id,h.name+" · "+h.free_cpu+" vCPU / "+h.free_ram+" GB free"]),true),
 async f=>{await api("/api/vms/"+id,"PATCH",{action:"migrate",target_host:f.target});toast("VM migrated")},"Migrate");
}
function terminateDialog(id){
 const vm=state.vms.find(v=>v.id===id);
 dialog("Terminate virtual machine",'<div class="full notice">Terminate '+esc(vm.name)+'? This operation is permanent and stops billing.</div>',
 async()=>{await api("/api/vms/"+id,"PATCH",{action:"terminate"});toast("VM terminated")},"Terminate");
}
async function actionHandler(action,id){
 switch(action){
  case "signout": signout();break;
  case "close-modal":closeModal();break;
  case "create-vm":createVM();break;
  case "create-group":createGroup();break;
  case "create-tenant":
   dialog("Add tenant",field("Tenant name","name","text","",'maxlength="64"',true)+field("Username","username","text","",'pattern="[a-z0-9_-]{3,32}"',true)+field("Initial password","password","password","",'minlength="10" maxlength="128" autocomplete="new-password"',true),
    async f=>{await api("/api/tenants","POST",f);toast("Tenant created")},"Add tenant");break;
  case "start-vm":await vmAction(id,"start");break;
  case "stop-vm":await vmAction(id,"stop");break;
  case "terminate-vm":terminateDialog(id);break;
  case "migrate-vm":migrateDialog(id);break;
  case "tenant-bill":selectedTenant=id;page="billing";await refresh();break;
  case "go-vms":page="vms";await refresh();break;
  case "go-billing":page="billing";await refresh();break;
  case "refresh":await refresh();toast("Console refreshed");break;
  case "consolidate":{
   dialog("Consolidate host pool",'<div class="full notice">Running VMs may migrate to pack the pool. Empty hosts will be powered off.</div>',
   async()=>{const r=await api("/api/consolidate","POST",{});toast(r.hosts_before+" → "+r.hosts_after+" hosts · "+r.watts_saved+" W estimated saved") },"Consolidate");break;
  }
  case "evaluate":{const r=await api("/api/groups/evaluate","POST",{});toast(r.scaled.length+" new instances added");await refresh();break}
  case "toggle-group":{const g=state.groups.find(x=>x.id===id);await api("/api/groups/"+id,"PATCH",{enabled:!g.enabled});await refresh();break}
 }
}
document.addEventListener("click",async ev=>{
 const demo=ev.target.closest("[data-demo]"),nav=ev.target.closest("[data-page]"),act=ev.target.closest("[data-action]");
 try{
  if(demo){await signIn(demo.dataset.demo,demo.dataset.demo==="admin"?"NimbusAdmin!26":"NimbusTenant!26");return}
  if(nav){page=nav.dataset.page;await refresh();return}
  if(act){await actionHandler(act.dataset.action,act.dataset.id);return}
  if(ev.target.classList.contains("overlay"))closeModal();
 }catch(err){toast(err.message,true)}
});
document.addEventListener("change",async ev=>{
 try{
  if(ev.target.id==="policy"){await api("/api/policy","PATCH",{policy:ev.target.value});await refresh();toast("Placement policy updated")}
  if(ev.target.id==="vm-status"){statusFilter=ev.target.value;document.getElementById("vm-rows").innerHTML=vmRows()}
  if(ev.target.id==="bill-tenant"){selectedTenant=ev.target.value;await refresh()}
 }catch(err){toast(err.message,true)}
});
document.addEventListener("input",ev=>{if(ev.target.id==="vm-search"){search=ev.target.value;document.getElementById("vm-rows").innerHTML=vmRows()}});
document.addEventListener("keydown",ev=>{if(ev.key==="Escape")closeModal()});
async function init(){
 try{localDemo=(await api("/api/public-config")).local_demo}catch{}
 if(token){try{await refresh();return}catch{signout()}}
 loginScreen();
}
init();
setInterval(async()=>{if(token&&state&&page==="overview"&&!modal.innerHTML&&!document.hidden){try{await refresh()}catch(err){toast(err.message,true)}}},30000);
