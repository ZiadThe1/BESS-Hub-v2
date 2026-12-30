// Finance tab and interconnection queue. Reference figures checked 30 Dec 2026.
let money=[];
const SRC={
  bnef:["BNEF cost survey 2026","https://about.bnef.com/insights/commodities/energy-storage-costs-2026/"],
  nrel:["NREL 2025 projections, as summarised by Caspr","https://www.caspr.ai/blog/why-do-battery-storage-cost-forecasts-disagree"],
  lbnl:["Berkeley Lab, Queued Up 2026","https://emp.lbl.gov/sites/default/files/2026-06/Queued%20Up%202026%20Edition.pdf"],
  iq:["interconnectionqueues.com","https://interconnectionqueues.com/"],
  glint:["Glint Solar","https://www.glintsolar.com/resources/everything-you-need-to-know-about-developing-battery-energy-storage-systems-bess"]};
const cite=(v,...k)=>k.forEach(x=>{const a=el("a","Source: "+SRC[x][0],el("div","",v));a.href=SRC[x][1];a.target="_blank";a.rel="noopener"});
function plot(v,head,config){
  const box=el("div","",v,"item");box.style.cursor="default";el("b",head,box);
  if(!window.Chart){el("p","Charts need an internet connection.",box);return}
  const wrap=el("div","",box);wrap.style.cssText="position:relative;height:240px";
  config.options={maintainAspectRatio:false,...config.options};clickable(config,head);money.push(new Chart(el("canvas","",wrap),config));
}
const bar=(labels,sets,extra={})=>({type:"bar",data:{labels,datasets:sets.map(([label,d,c])=>({label,data:d,backgroundColor:c}))},options:extra});
const AUCTIONS=[
 ["Italy MACSE, Nov 2026","EUR 11,382","per MWh-year, weighted average","https://taiyangnews.info/storage/italy-second-macse-storage-auction-results"],
 ["Italy capacity market 2028, North and Centre-North","EUR 86,000","per de-rated MW-year, new capacity","https://download.terna.it/terna/Terna_capacity_market_esiti_asta_2028_8df60565531cb86.pdf"],
 ["Italy capacity market 2028, South","EUR 35,000","per de-rated MW-year, new capacity","https://download.terna.it/terna/Terna_capacity_market_esiti_asta_2028_8df60565531cb86.pdf"],
 ["Italy capacity market 2028, Sicily","EUR 48,000","per de-rated MW-year, new capacity","https://download.terna.it/terna/Terna_capacity_market_esiti_asta_2028_8df60565531cb86.pdf"],
 ["Brazil LRCAP, Dec 2026, local content","BRL 817,000","per MW-year, average, provisional","https://www.ess-news.com/2026/12/03/brazils-first-battery-capacity-auction-awards-2-17-gw-at-53-58-discount/"],
 ["Brazil LRCAP, Dec 2026, open","BRL 738,000","per MW-year, average, provisional","https://www.pv-magazine.com/2026/12/07/brazils-storage-auctions-secure-3-gw-of-capacity-confirm-competitiveness-of-local-content/"]];
const link2=(text,url,p)=>{if(/^https?:/.test(url||"")){const a=el("a",text,p);a.href=url;a.target="_blank";a.rel="noopener"}};
function table(v,heads,rows){
  const wrap=el("div","",v);wrap.style.overflowX="auto";const t=el("table","",wrap);t.style.cssText="border-collapse:collapse;width:100%;font-size:13px;background:var(--card)";
  [heads,...rows].forEach((r,i)=>{const tr=el("tr","",t);r.forEach(x=>{const c=el(i?"td":"th","",tr);c.style.cssText="padding:6px;border-bottom:1px solid var(--line);text-align:left";x&&x.url?link2("Open",x.url,c):c.textContent=x??""})});
}
function perKwh(p){ // only plain US dollar amounts
  const m=/(?:^|[^A-Z])(?:US\$|USD|\$)\s?([\d,.]+)\s?(billion|bn|million|m\b)/i.exec(p.capex||"");
  if(!m||!p.mwh)return "";
  return Math.round(parseFloat(m[1].replaceAll(",",""))*(/^b/i.test(m[2])?1e9:1e6)/(p.mwh*1000));
}
const getPool=()=>(window.allProjects&&window.allProjects.length?window.allProjects:data).filter(p=>p.record_scope!=="Portfolio / Auction Total");
const when=p=>Date.parse(p.announced||p.date_added||"");
function estimate(p){
  const pool=getPool();
  const usable=pool.filter(c=>{const k=perKwh(c);return k>=50&&k<=1000&&c.source_url!==p.source_url&&c.status!=="M&A"});
  const near=c=>(!when(p)||!when(c)||Math.abs(when(p)-when(c))<=365*864e5)&&(!p.duration_hrs||!c.duration_hrs||Math.abs(p.duration_hrs-c.duration_hrs)<=1.5);
  for(const [basis,same] of [["country",c=>p.country&&c.country===p.country],["region",c=>p.region!=="Unassigned"&&c.region===p.region]]){
    const k=usable.filter(c=>same(c)&&near(c)).map(perKwh).sort((a,b)=>a-b);
    if(k.length>=3){
      const mid=Math.floor(k.length/2),med=k.length%2?k[mid]:(k[mid-1]+k[mid])/2,usd=x=>(x*p.mwh/1000).toFixed(0);
      return [usd(med),`${usd(k[0])} to ${usd(k[k.length-1])}`,`${k.length} similar deals, same ${basis}`];
    }
  }
  return [(109*p.mwh/1000).toFixed(0),"",`BNEF 2026 global turnkey average (US$109/kWh), not project-specific`];
}

function financeTables(v){
  const scoped=scopedList(data);
  const deals=scoped.filter(p=>p.capex||p.award_price).sort((a,b)=>(b.announced||b.date_added||"").localeCompare(a.announced||a.date_added||""));
  const kpi=el("div","",v,"kpis");
  [["With financials",deals.length],["With award price",scoped.filter(p=>p.award_price).length],["Coverage",(scoped.length?Math.round(deals.length/scoped.length*100):0)+"%"]].forEach(([l,n])=>{const c=el("div","",kpi);el("b",n,c);el("span",l,c)});
  el("h3","Project financials from tracked deals",v);
  const heads=["Date","Project","Country","MW","MWh","Award price","Investment or financing","US$/kWh","Source"];
  const rows=deals.map(p=>[p.announced||p.date_added,title(p),p.country,p.mw,p.mwh,p.award_price,p.capex,perKwh(p),{url:p.source_url}]);
  if(rows.length)table(v,heads,rows);else el("p","No figures captured for this market yet.",v);
  if(rows.length)el("button","Export CSV",el("div","",v,"row")).onclick=()=>{
    const q=x=>{let s=String(x?.url??x??"");if(/^[=+\-@]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
    file("bess-finance.csv","\ufeff"+[heads,...rows].map(r=>r.map(q).join(",")).join("\n"));
  };
  el("p","US$/kWh is calculated only for plain US dollar figures. The amount may cover solar, grid works or a whole portfolio, so open the source before quoting it.",v);
  el("h3","Estimated cost where none is published",v);
  const note=el("div","",v,"item");note.style.cssText="cursor:default;border-left-color:#f2a541";
  el("b","Disclaimer: these are estimates, not reported prices.",note);
  el("div","Each uses the median US$/kWh of at least 3 tracked single-project deals from the same country or region, within 12 months and similar duration where known. Failing that, a global equipment benchmark is used, which is usually lower than full project cost.",note);
  const guess=scoped.filter(p=>p.mwh&&!p.capex&&p.type!=="Tender"&&p.status!=="M&A").map(p=>[p.announced||p.date_added,title(p),p.country,p.mwh,...estimate(p)]);
  const cols=["Date","Project","Country","MWh","Estimate, US$ million","Range, US$ million","Based on"];
  if(guess.length){
    table(v,cols,guess);
    el("button","Export estimates CSV",el("div","",v,"row")).onclick=()=>{
      const q=x=>{let s=String(x??"");if(/^[=+\-@]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
      file("bess-estimates.csv","\ufeff"+['"ESTIMATES, NOT REPORTED PRICES"',...[cols,...guess].map(r=>r.map(q).join(","))].join("\n"));
    };
  } else el("p","No projects with a known MWh are missing a cost here.",v);
  el("h3","Published auction results (all markets, fixed at 30 Dec 2026)",v);
  table(v,["Auction","Price","Basis","Source"],AUCTIONS.map(([a,b,c,u])=>[a,b,c,{url:u}]));
  el("p","Different currencies and units: do not compare these directly.",v);
}

const _analysis=views.Analysis;
views.Analysis=v=>{
  _analysis(v);money.forEach(c=>c.destroy());money=[];
  el("h3","Interconnection queue (reference data, not from your deals)",v);
  plot(v,"US storage waiting to connect, end 2025 (GW)",{...{...bar(["All US","ERCOT"],[["GW",[749,165],"#0f7c80"]]),source:AUCTIONS[1][3]},source:SRC.lbnl[1]});
  el("p","Historically only about 13% of queued capacity (all technologies) has been built, so a queue is not a pipeline forecast.",v);cite(v,"lbnl","iq");
  plot(v,"Germany battery connection requests, 2025 (GW)",{...bar(["Applications","Confirmed commitments"],[["GW",[720,78],"#5b6ee1"]]),source:SRC.glint[1]});
  el("p","Italy: 316.6 GW of connection requests at 30 June 2026, 4% with firm contracts, 74% in the south and islands. This covers more than batteries.",v);cite(v,"glint");
};

views.Finance=v=>{
  money.forEach(c=>c.destroy());money=[];
  const top=el("div","",v),rest=el("div","",v);
  financeTables(rest);
  const usd=p=>{const m=/(?:^|[^A-Z])(?:US\$|USD|\$)\s?([\d,.]+)\s?(billion|bn|million|m\b)/i.exec(p.capex||"");return m?parseFloat(m[1].replaceAll(",",""))*(/^b/i.test(m[2])?1000:1):0};
  const deals=scopedList(data).filter(p=>p.type!=="Tender"&&p.status!=="M&A");
  const real=deals.filter(p=>usd(p)>0),other=deals.filter(p=>(p.capex||p.award_price)&&!usd(p));
  const guess=deals.filter(p=>!p.capex&&p.mwh),none=deals.length-real.length-other.length-guess.length;
  plot(top,"What we know about project costs",{drill:(d,i)=>[real,other,guess,deals.filter(p=>!real.includes(p)&&!other.includes(p)&&!guess.includes(p))][i],type:"doughnut",data:{labels:["Reported in US$","Reported, other currency or auction price","Estimate only","No basis to estimate"],
    datasets:[{data:[real.length,other.length,guess.length,none],backgroundColor:["#0f7c80","#3fc1c0","#f2a541","#8a9ba8"]}]},options:{plugins:{legend:{position:"bottom"}}}});
  const sideways={indexAxis:"y",plugins:{legend:{display:false}}};
  const big=[...real].sort((a,b)=>usd(b)-usd(a)).slice(0,10);
  if(big.length)plot(top,"Largest reported investments (US$ million)",{...bar(big.map(p=>title(p).slice(0,40)),[["Reported",big.map(usd),"#0f7c80"]],sideways),drill:(d,i)=>[big[i]]});
  const sums={};
  const add=(p,i,x)=>{const c=p.country||"Unknown";(sums[c]??=[0,0])[i]+=x};
  real.forEach(p=>add(p,0,usd(p)));
  guess.forEach(p=>add(p,1,Number(estimate(p)[0])));
  const names=Object.keys(sums).sort((a,b)=>sums[b][0]+sums[b][1]-sums[a][0]-sums[a][1]).slice(0,10);
  if(names.length){
    plot(top,"Cost by country (US$ million): reported and estimated",{drill:(d,i)=>(d?guess:real).filter(p=>(p.country||"Unknown")===names[i]),...bar(names,[["Reported",names.map(n=>sums[n][0]),"#0f7c80"],["Estimate",names.map(n=>Math.round(sums[n][1])),"#f2a541"]],{indexAxis:"y"})});
    el("p","Orange bars are estimates, not reported prices. Reported amounts may cover more than the battery.",top);
  }
  const points=real.filter(p=>p.mwh&&(p.announced||p.date_added)&&perKwh(p)>=50&&perKwh(p)<=1000);
  if(points.length>2)plot(top,"Reported investment per kWh over time (US$)",{drill:(d,i)=>[points[i]],type:"scatter",data:{datasets:[{label:"Tracked deals",data:points.map(p=>({x:Date.parse(p.announced||p.date_added),y:perKwh(p)})),backgroundColor:"#0f7c80",pointRadius:5}]},
    options:{plugins:{tooltip:{callbacks:{label:c=>`${title(points[c.dataIndex])}: US$${c.parsed.y}/kWh`}}},scales:{x:{ticks:{callback:t=>new Date(t).toISOString().slice(0,7)}}}}});
  plot(top,"Italy capacity market 2028, new capacity (EUR per de-rated MW-year)",bar(["North and Centre-North","Sicily","South"],[["EUR",[86000,48000,35000],"#5b6ee1"]],{plugins:{legend:{display:false}}}));
  plot(top,"Brazil storage auctions 2026 (BRL per MW-year)",{...bar(["Local content","Open"],[["BRL",[817000,738000],"#9d6bbf"]],{plugins:{legend:{display:false}},scales:{y:{beginAtZero:true}}}),source:AUCTIONS[4][3]});
  plot(top,"US installed four-hour cost projection, NREL (2024 US$/kWh)",{...bar(["2024","2030 low","2030 mid","2030 high"],[["US$/kWh",[334,207,279,354],"#d1495b"]],{plugins:{legend:{display:false}},scales:{y:{beginAtZero:true}}}),source:SRC.nrel[1]});
  cite(top,"nrel");
};
