// Analysis tab. Uses data, views, el, card, draw, scopedList, includePortfolios from index.html and Chart.js
let market="All markets",charts=[];
const ZONES={"ERCOT (Texas)":/ercot|texas/i,"CAISO (California)":/caiso|california/i};
const COLORS=["#0f7c80","#3fc1c0","#f2a541","#5b6ee1","#d1495b","#7fb069","#9d6bbf","#8a9ba8"];
views.Analysis=v=>{
  charts.forEach(c=>c.destroy());charts=[];
  if(!window.Chart)return el("p","Charts need an internet connection. Reconnect and reload.",v);
  Chart.defaults.color=getComputedStyle(document.body).color;
  const hdr=el("div","",v,"row");el("h3",market,hdr);
  const lbl=el("label","",hdr,"toggle"),cb=el("input","",lbl);cb.type="checkbox";cb.checked=includePortfolios;
  cb.onchange=()=>{includePortfolios=cb.checked;draw()};el("span","Include portfolio/national totals",lbl);

  const inMarket=p=>market==="All markets"||(ZONES[market]?ZONES[market].test([p.grid_zone,p.headline].join(" ")):p.country===market);
  const base=scopedList(data).filter(p=>inMarket(p));
  const every=base.filter(p=>p.type!=="Tender"),list=every.filter(p=>p.status!=="M&A");
  const sum=(l,k)=>l.reduce((t,p)=>t+(Number(p[k])||0),0),mwh=l=>sum(l,"mwh"),pct=(a,b)=>b?Math.round(a/b*100):0;
  const group=(l,f)=>{const g={};l.forEach(p=>{const k=f(p);if(k)(g[k]??=[]).push(p)});return Object.entries(g)};
  const top=(f,value,n=10)=>group(list,f).map(([k,l])=>[k,value(l),l]).filter(x=>x[1]>0).sort((a,b)=>b[1]-a[1]).slice(0,n);
  const kpi=el("div","",v,"kpis"),sized=list.filter(p=>p.mw);
  [["Projects",list.length],["GW",(sum(list,"mw")/1000).toFixed(1)],["GWh",(mwh(list)/1000).toFixed(1)],["Developers",group(list,p=>p.developer).length],["Average MW",sized.length?Math.round(sum(sized,"mw")/sized.length):"n/a"],["Open tenders",base.filter(p=>p.type==="Tender").length]].forEach(([l,n])=>{const c=el("div","",kpi);el("b",n,c);el("span",l,c)});
  const excludedPort=data.filter(p=>inMarket(p)&&p.record_scope==="Portfolio / Auction Total").length;
  el("p",`Announced deals found in news. ${every.length-list.length} M&A deal(s)${includePortfolios?"":` and ${excludedPort} portfolio/national total(s)`} excluded.`,v);

  function chart(head,config,height=260){
    const box=el("div","",v,"item");box.style.cursor="default";el("b",head,box);
    const wrap=el("div","",box);wrap.style.cssText=`position:relative;height:${height}px`;
    config.options={maintainAspectRatio:false,...config.options};clickable(config,head);
    const c=new Chart(el("canvas","",wrap),config);charts.push(c);
    el("button","Save chart image",box).onclick=()=>{
      const a=document.createElement("a");a.href=c.toBase64Image();
      a.download=`${market}_${head}`.replace(/[^a-z0-9_\- ]+/gi,"").replace(/\s+/g,"_")+".png";a.click();
    };
    return box;
  }
  const none={plugins:{legend:{display:false}}};
  function ranking(head,rows,unit){
    if(!rows.length)return;
    chart(head,{type:"bar",data:{labels:rows.map(r=>r[0]),datasets:[{label:unit,data:rows.map(r=>r[1]),backgroundColor:COLORS[0]}]},
      drill:(d,i)=>rows[i][2],options:{indexAxis:"y",...none}},60+rows.length*28);
  }
  function donut(head,f){
    const rows=top(f,l=>l.length,8);if(rows.length)chart(head,{drill:(d,i)=>rows[i][2],type:"doughnut",data:{labels:rows.map(r=>r[0]),datasets:[{data:rows.map(r=>r[1]),backgroundColor:COLORS}]},options:{plugins:{legend:{position:"right"}}}},220);
  }
  const years=group(list,p=>p.announced?.slice(0,4)).sort();
  if(years.length)chart("Announced MWh by year",{drill:(d,i)=>years[i][1],type:"bar",data:{labels:years.map(y=>y[0]),datasets:[{data:years.map(y=>mwh(y[1])),backgroundColor:COLORS[3]}]},options:{plugins:{legend:{display:false}}}},220);
  const months=group(list,p=>p.announced?.slice(0,7)).sort();let run=0;
  if(months.length)chart("Announced MWh per month and running total",{drill:(d,i)=>d===0?months.slice(0,i+1).flatMap(m=>m[1]):months[i][1],data:{labels:months.map(m=>m[0]),datasets:[
    {type:"line",label:"Running total",data:months.map(m=>run+=mwh(m[1])),borderColor:COLORS[2],yAxisID:"y1"},
    {type:"bar",label:"Per month",data:months.map(m=>mwh(m[1])),backgroundColor:COLORS[0]}]},options:{scales:{y1:{position:"right",grid:{display:false}}}}});
  ranking("Top developers by MWh",top(p=>p.developer,mwh),"MWh");
  ranking("Top developers by number of projects",top(p=>p.developer,l=>l.length),"Projects");
  const devs=top(p=>p.developer,mwh,15);
  if(devs.length)chart("Developer map: activity against capacity",{drill:d=>devs[d][2],type:"bubble",data:{datasets:devs.map(([k,n,l],i)=>({label:k,data:[{x:l.length,y:n,r:Math.min(28,6+Math.sqrt(n)/8)}],backgroundColor:COLORS[i%8]}))},
    options:{scales:{x:{title:{display:true,text:"Projects"},ticks:{stepSize:1}},y:{title:{display:true,text:"MWh"}}}}},340);
  const places=top(p=>market==="All markets"?p.country:p.developer,l=>l.length),states=[...new Set(list.map(p=>p.status||"Not reported"))];
  if(places.length)chart(market==="All markets"?"Countries by project stage":"Developers by project stage",{drill:(d,i)=>places[i][2].filter(p=>(p.status||"Not reported")===states[d]),type:"bar",data:{labels:places.map(r=>r[0]),
    datasets:states.map((st,i)=>({label:st,backgroundColor:COLORS[i%8],data:places.map(r=>r[2].filter(p=>(p.status||"Not reported")===st).length)}))},
    options:{indexAxis:"y",scales:{x:{stacked:true},y:{stacked:true}}}},340);
  donut("Project status",p=>p.status||"Not reported");
  donut("Revenue model",p=>p.revenue_model||"Not reported");
  donut("AI cross-check",p=>p.verify_status||"Not checked yet");
  donut("Duration",p=>p.duration_hrs?(p.duration_hrs<3?"Up to 3 h":p.duration_hrs<6?"3 to 6 h":"6 h and longer"):"Not reported");
  const bins=[["Under 50 MW",0,50],["50 to 100",50,100],["100 to 250",100,250],["250 to 500",250,500],["500 and up",500,1e9]];
  chart("Project size",{drill:(d,i)=>sized.filter(p=>p.mw>=bins[i][1]&&p.mw<bins[i][2]),type:"bar",data:{labels:bins.map(b=>b[0]),datasets:[{data:bins.map(([,a,b])=>sized.filter(p=>p.mw>=a&&p.mw<b).length),backgroundColor:COLORS[3]}]},options:none},220);
  ranking("Offtakers and utilities",top(p=>p.offtaker,l=>l.length),"Deals");
  ranking("Battery suppliers",top(p=>p.battery_supplier,l=>l.length),"Deals");
  const fields=[["Developer","developer"],["MW","mw"],["MWh","mwh"],["Status","status"],["Revenue","revenue_model"],["Supplier","battery_supplier"]];
  chart("How complete the data is (% of projects)",{drill:(d,i)=>list.filter(p=>!p[fields[i][1]]),note:"Projects MISSING this field.",type:"bar",data:{labels:fields.map(f=>f[0]),datasets:[{data:fields.map(([,k])=>pct(list.filter(p=>p[k]).length,list.length)),backgroundColor:COLORS[7]}]},options:{...none,scales:{y:{max:100,beginAtZero:true}}}},200);
  el("h3","What the numbers say",v);
  if(list.length<10)return el("p",`Only ${list.length} projects: too few to draw conclusions.`,v);
  const all=top(p=>p.developer,mwh,1e4),share=pct(all.slice(0,3).reduce((t,r)=>t+r[1],0),mwh(list));
  const count=r=>list.filter(p=>r.test(p.status||"")).length,early=count(/Announced|Permitted/),ready=count(/RTB|Financed|Construction/);
  const rev=r=>list.filter(p=>r.test(p.revenue_model||"")).length,merchant=rev(/Merchant|Arbitrage|Ancillary/),contracted=rev(/Toll|MACSE|Capacity|PPA/);
  [`The three largest developers hold ${share}% of reported MWh. ${early} projects are early stage and ${ready} are being financed or built. ${contracted} report contracted revenue and ${merchant} market revenue.`,
   "Suggested approach (rules of thumb, not market advice):",
   share>60?"Concentrated: treat the top developers as named accounts.":"Fragmented: build one repeatable offer for mid-size developers.",
   early>ready?"Early stage dominates: lead with sizing, revenue cases and grid studies.":"Build stage dominates: lead with commissioning support and dispatch software.",
   merchant>contracted?"Market revenue leads: pitch optimisation and forecasting.":contracted>merchant?"Contracted revenue leads: pitch bid support and performance compliance.":"Confirm the revenue mix before pitching.",
   all.length?"Research first: "+all.slice(0,3).map(r=>r[0]).join(", ")+".":""].forEach(t=>el("p",t,v));
};
