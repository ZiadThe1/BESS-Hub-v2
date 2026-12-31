// Calendar, revenue indicators, digest and company profiles
(()=>{
const get=u=>fetch(u,{cache:"no-store"}).then(r=>r.ok?r.json():null).catch(()=>null);
let events=[],prices={},company="",zone="",line;
const anchor=(t,u,p)=>{if(/^https?:/.test(u||"")){const a=el("a",t,p);a.href=u;a.target="_blank";a.rel="noopener"}};
const DAY=864e5,iso=t=>new Date(t).toISOString().slice(0,10);
let mine=[],kind="All types",span=7,comment="";
try{mine=JSON.parse(localStorage.getItem("bess-events"))||[];comment=localStorage.getItem("bess-comment")||""}catch{}
const keep=(k,v)=>{try{localStorage.setItem(k,v)}catch{}};
const picked=()=>document.querySelector("header select")?.value||"All markets";
function upcoming(){
  events.forEach(e=>{if(e.market==="Brasil")e.market="Brazil"});
  const today=iso(Date.now()),m=picked().split(" (")[0];
  return [...events,...mine].filter(e=>e.date>=today&&(picked()==="All markets"||(e.market+" "+e.event).toLowerCase().includes(m.toLowerCase()))).sort((a,b)=>a.date.localeCompare(b.date));
}
const left=e=>Math.round((Date.parse(e.date)-Date.parse(iso(Date.now())))/DAY);
function ics(list){
  const clean=t=>String(t).replace(/[\\;,]/g,"\\$&").replace(/\r?\n/g," ");
  file("bess-calendar.ics",["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//BESS Hub//EN",...list.flatMap((e,i)=>["BEGIN:VEVENT",`UID:${e.date}-${i}@bess-hub`,`DTSTAMP:${iso(Date.now()).replaceAll("-","")}T000000Z`,`DTSTART;VALUE=DATE:${e.date.replaceAll("-","")}`,`SUMMARY:${clean(e.market+": "+e.event)}`,`DESCRIPTION:${clean(e.url||"Added by me")}`,"END:VEVENT"]),"END:VCALENDAR"].join("\r\n"));
}
views.Calendar=v=>{
  const all=upcoming(),kp=el("div","",v,"kpis");
  [["Next 30 days",all.filter(e=>left(e)<=30).length],["31 to 90 days",all.filter(e=>left(e)>30&&left(e)<=90).length],["All upcoming",all.length]].forEach(([l,n])=>{const c=el("div","",kp);el("b",n,c);el("span",l,c)});
  const bar=el("div","",v,"row"),s=el("select","",bar);
  ["All types",...new Set(all.map(e=>e.type||"Other"))].forEach(k=>el("option",k,s));s.value=kind;s.onchange=()=>{kind=s.value;draw()};
  const list=all.filter(e=>kind==="All types"||(e.type||"Other")===kind);
  el("button","Add to my calendar (.ics)",bar).onclick=()=>ics(list);
  let month="";
  list.forEach(e=>{
    const m=new Date(e.date+"T00:00:00Z").toLocaleDateString("en-GB",{month:"long",year:"numeric",timeZone:"UTC"});
    if(m!==month){month=m;el("h3",m,v)}
    const c=el("div","",v,"item"),n=left(e);c.style.cursor="default";c.style.borderLeftColor=n<=14?"#d1495b":n<=45?"#f2a541":"var(--teal)";
    el("b",`${Number(e.date.slice(8))} · ${e.market}`,c);el("small",`${e.event}. ${e.type||"Other"}, ${n===0?"today":"in "+n+" days"}.`,c);
    if(e.url)anchor("Confirm in source",e.url,c);
    else el("button","Remove",c).onclick=()=>{mine=mine.filter(x=>x!==e);keep("bess-events",JSON.stringify(mine));draw()};
  });
  if(!list.length)el("p","No dated events for this selection. Run src/extras.py or add your own dates below.",v);
  el("h3","Add your own date",v);
  const f=el("div","",v,"row"),d=el("input","",f),mk=el("input","",f),what=el("input","",f);d.type="date";mk.placeholder="Market";what.placeholder="What happens";
  el("button","Add",f).onclick=()=>{if(!d.value||!mk.value||!what.value)return;mine.push({date:d.value,market:mk.value,event:what.value,type:"My date"});keep("bess-events",JSON.stringify(mine));draw()};
  el("p","Dates you add stay on this device. Red is within 14 days, orange within 45.",v);
};
views.Revenue=v=>{
  el("h3","Day-ahead price spreads, Europe",v);
  const zones=Object.keys(prices);
  if(!zones.length)return el("p","No price data yet. Run src/extras.py.",v);
  zone=zone||zones[0];const s=el("select","",v);zones.forEach(z=>el("option",z,s));s.value=zone;s.onchange=()=>{zone=s.value;draw()};
  const months=Object.keys(prices[zone]),box=el("div","",v,"item");box.style.cssText="height:260px;position:relative";
  line?.destroy();
  if(window.Chart)line=new Chart(el("canvas","",box),clickable({source:"https://energy-charts.info",type:"line",data:{labels:months,datasets:[0,1].map(i=>({label:(i?4:2)+"-hour spread, EUR/MWh",data:months.map(m=>prices[zone][m][i]),borderColor:i?"#f2a541":"#0f7c80"}))},options:{maintainAspectRatio:false}},"Price spread"));
  el("p","Monthly average of each day's highest minus lowest price hours (UTC days). This is a perfect-foresight indicator before losses, fees and ancillary income, not expected revenue. Current month is partial.",v);
  anchor("Data: energy-charts.info, Bundesnetzagentur | SMARD.de, CC BY 4.0","https://energy-charts.info",v);
};
function report(){
  const now=Date.now(),from=iso(now-span*DAY),before=iso(now-2*span*DAY),date=p=>p.announced||p.date_added||"";
  const pool=scopedList(data);
  const deals=pool.filter(p=>p.type!=="Tender"&&p.status!=="M&A"),fresh=deals.filter(p=>date(p)>=from),prior=deals.filter(p=>date(p)>=before&&date(p)<from);
  const gwh=l=>(l.reduce((t,p)=>t+(Number(p.mwh)||0),0)/1000).toFixed(1),markets_={};
  fresh.forEach(p=>{if(p.country)markets_[p.country]=(markets_[p.country]||0)+1});
  const busiest=Object.entries(markets_).sort((a,b)=>b[1]-a[1]).slice(0,3).map(([k,n])=>`${k} (${n})`).join(", ");
  const line=p=>({text:[title(p),p.country,p.developer,p.mwh&&p.mwh+" MWh",p.status].filter(Boolean).join(" · "),url:p.source_url});
  return {title:`BESS market digest: ${picked()}, ${from} to ${iso(now)}`,sections:[
    ["At a glance",[{text:`${fresh.length} single-project deals, ${gwh(fresh)} GWh reported (previous ${span} days: ${prior.length} deals, ${gwh(prior)} GWh).`},...(busiest?[{text:"Most active: "+busiest+"."}]:[])]],
    ["My comment",comment?[{text:comment}]:[]],
    ["Largest deals",[...fresh].sort((a,b)=>(b.mwh||0)-(a.mwh||0)).slice(0,5).map(line)],
    ["Open tenders",data.filter(p=>p.type==="Tender"&&date(p)>=from).slice(0,5).map(line)],
    ["Dates in the next 60 days",upcoming().filter(e=>left(e)<=60).slice(0,8).map(e=>({text:`${e.date} · ${e.market}: ${e.event}`,url:e.url}))],
    ["Rules and auctions in the news",news.slice(0,6).map(n=>({text:n.title,url:n.url}))]
  ].filter(x=>x[1].length),foot:"AI-collected from news, counted by publication/added date. Verify before relying on it. Prepared by Ziad Abdelfattah."};
}
const esc=t=>String(t).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
views.Digest=v=>{
  const r=report(),bar=el("div","",v,"row"),s=el("select","",bar);
  [[7,"Last 7 days"],[14,"Last 14 days"],[30,"Last 30 days"]].forEach(([n,l])=>{el("option",l,s).value=n});s.value=span;s.onchange=()=>{span=Number(s.value);draw()};
  const plain=[r.title,"",...r.sections.flatMap(([h,l])=>[h.toUpperCase(),...l.map(x=>"- "+x.text+(x.url?"\n  "+x.url:"")),""]),r.foot].join("\n");
  el("button","Copy",bar).onclick=e=>navigator.clipboard.writeText(plain).then(()=>e.target.textContent="Copied").catch(()=>e.target.textContent="Copy failed");
  el("button","Download Word",bar).onclick=()=>file("bess-digest.doc",`<html><head><meta charset="utf-8"></head><body style="font-family:Calibri"><h1 style="color:#0b2545">${esc(r.title)}</h1>`+r.sections.map(([h,l])=>`<h2 style="color:#0f7c80">${esc(h)}</h2><ul>`+l.map(x=>`<li>${esc(x.text)}${/^https?:/.test(x.url||"")?` (<a href="${esc(x.url)}">source</a>)`:""}</li>`).join("")+"</ul>").join("")+`<p><i>${esc(r.foot)}</i></p></body></html>`);
  const t=el("textarea","",v);t.rows=3;t.placeholder="Your comment: what this means for us and what to do next";t.value=comment;
  t.onchange=()=>{comment=t.value;keep("bess-comment",comment);draw()};
  const page=el("div","",v,"item");page.style.cursor="default";el("h3",r.title,page);
  r.sections.forEach(([h,l])=>{el("h4",h,page);const u=el("ul","",page);l.forEach(x=>{const li=el("li",x.text+" ",u);if(x.url)anchor("source",x.url,li)})});
  el("small",r.foot,page);
};
const companies=views.Companies;
views.Companies=v=>{
  const names=[...new Set(data.map(p=>p.developer).filter(Boolean))].sort();
  const s=el("select","",v);el("option","Company profile: choose",s).value="";names.forEach(n=>el("option",n,s));s.value=company;s.onchange=()=>{company=s.value;draw()};
  if(!names.includes(company))return companies(v);
  const list=data.filter(p=>p.developer===company).sort((a,b)=>(b.announced||b.date_added||"").localeCompare(a.announced||a.date_added||""));
  const uniq=k=>[...new Set(list.map(p=>p[k]).filter(Boolean))].join(", ")||"Not reported";
  el("h3",company,v);
  [["Tracked entries",list.length],["Single-project MWh",list.filter(p=>p.type!=="Tender"&&p.status!=="M&A"&&p.record_scope!=="Portfolio / Auction Total").reduce((t,p)=>t+(Number(p.mwh)||0),0)],["Markets",uniq("country")],["Battery suppliers",uniq("battery_supplier")],["Offtakers",uniq("offtaker")],["Revenue models",uniq("revenue_model")]].forEach(([k,x])=>el("div",`${k}: ${x}`,v));
  anchor("Search latest news","https://news.google.com/search?q="+encodeURIComponent(company+" battery storage"),v);
  el("h3","Projects, newest first",v);list.forEach(p=>card(p,v));
};
const markets_=views.Markets;
views.Markets=v=>{
  if(typeof ZONES==="undefined"||!ZONES[country])return markets_(v);
  const old=data;data=old.filter(p=>ZONES[country].test([p.grid_zone,p.headline].join(" "))).map(p=>({...p,country}));
  markets_(v);data=old;
};
Promise.all([get("data/calendar.json"),get("data/spreads.json")]).then(([a,b])=>{events=Array.isArray(a)?a:[];prices=(b&&typeof b==="object"&&!Array.isArray(b))?b:{};draw()});
})();
