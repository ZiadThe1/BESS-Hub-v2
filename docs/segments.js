// Suggested approach for each client segment, using deals in the selected market
const SEGMENTS=[
 {name:"Developers and IPPs",field:"developer",need:"Winning bids and making projects bankable.",consult:"Revenue cases, sizing, bid and grid-connection support.",software:"Dispatch and revenue-stacking tool.",ask:"Which revenue assumption is your lender challenging most?",when:p=>/Announced|Permitted|RTB/.test(p.status||"")},
 {name:"Utilities and offtakers",field:"offtaker",need:"Flexibility with predictable cost and availability.",consult:"Tender design, toll pricing, bid evaluation.",software:"Availability and contract-compliance monitoring.",ask:"How will you verify the performance you are paying for?",when:p=>/Toll|Offtake|PPA/.test(p.revenue_model||"")},
 {name:"Investors and lenders",need:"Confidence that revenue covers debt.",consult:"Technical due diligence and downside revenue cases.",software:"Portfolio performance and degradation reporting.",ask:"What downside case does your credit committee require?",when:p=>p.capex||p.status==="Financed"||p.status==="M&A"},
 {name:"EPC contractors and integrators",field:"integrator",need:"Delivering on time and meeting performance guarantees.",consult:"Design review, grid-code and commissioning support.",software:"Testing and guarantee tracking.",ask:"Where do your performance guarantees carry the most risk?",when:p=>/Financed|Construction/.test(p.status||"")},
 {name:"Battery and PCS suppliers",field:"battery_supplier",need:"Entering new markets and managing warranties.",consult:"Market entry and local requirement studies.",software:"Warranty and state-of-health analytics.",ask:"Which new market is hardest to qualify for?",when:p=>p.battery_supplier||p.pcs_supplier},
 {name:"Large energy users and data centres",need:"Reliable supply and lower demand costs.",consult:"Behind-the-meter feasibility and tariff analysis.",software:"Peak-shaving optimisation.",ask:"What does an hour of outage or a demand peak cost you?",when:p=>/data cent|industrial|mine|mining|factory/i.test([p.headline,p.project_name].join(" "))},
 {name:"Governments, grid operators and regulators",need:"Well-designed auctions and grid rules.",consult:"Auction design, grid codes and system studies.",software:"Pipeline and delivery tracking.",ask:"How will you ensure awarded projects get built?",when:p=>p.type==="Tender"}
];
views.Segments=v=>{
  const pool=scopedList(data),deals=pool.filter(p=>p.type!=="Tender"&&p.status!=="M&A");
  const n=r=>deals.filter(p=>r.test(p.revenue_model||"")).length,contracted=n(/Toll|MACSE|Capacity|PPA|Offtake/),merchant=n(/Merchant|Arbitrage|Ancillary/);
  const angle=contracted+merchant<5?"Too few revenue models reported to set an angle: ask the client first.":contracted>merchant?"This market leans contracted: lead with bid quality and availability compliance.":"This market leans merchant: lead with revenue forecasting and optimisation.";
  el("p",angle,v);
  const text=["BESS client approach: "+angle];
  SEGMENTS.forEach(s=>{
    const hits=pool.filter(s.when),g={};
    if(s.field)pool.forEach(p=>{if(p[s.field])(g[p[s.field]]??=[]).push(p)});
    const accounts=Object.entries(g).sort((a,b)=>b[1].length-a[1].length).slice(0,5);
    const box=el("details","",v,"item");el("summary",`${s.name} (${hits.length} signals)`,box);
    [["Their need",s.need],["Consulting offer",s.consult],["Software offer",s.software],["Opening question",s.ask]].forEach(([k,x])=>{el("h4",k,box);el("div",x,box)});
    el("h4","Accounts to research first",box);
    if(!accounts.length)el("div","No names in the data for this segment: identify them by hand.",box);
    accounts.forEach(([name,l])=>el("button",`${name} (${l.length})`,box).onclick=()=>drill(name,"",l));
    el("button",`Show the ${hits.length} signal projects`,el("div","",box,"row")).onclick=()=>drill(s.name,"",hits);
    text.push("",s.name.toUpperCase(),"Need: "+s.need,"Consulting: "+s.consult,"Software: "+s.software,"Ask: "+s.ask,"Accounts: "+(accounts.map(a=>a[0]).join(", ")||"to identify"));
  });
  el("button","Download approach plan",el("div","",v,"row")).onclick=()=>file("bess-client-approach.txt",text.join("\n"));
  el("small","Needs, offers and questions are suggested starting points, not research findings.",v);
};
