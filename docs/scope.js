// One global market dropdown that filters every tab
(()=>{
  let everything=null;
  const pick=el("select",""),head=document.querySelector("header");
  pick.setAttribute("aria-label","Market");pick.style.cssText="margin-top:10px;width:100%";head.append(pick);
  const test=name=>p=>name==="All markets"||(ZONES[name]?ZONES[name].test([p.grid_zone,p.headline].join(" ")):p.country===name);
  const original=draw;
  draw=()=>{
    if(!everything&&data.length){
      everything=data;
      window.allProjects=everything;
      ["All markets",...Object.keys(ZONES),...[...new Set([...data.map(p=>p.country),...markets.map(m=>m.country)].filter(Boolean))].sort()].forEach(n=>el("option",n,pick));
    }
    original();
  };
  pick.onchange=()=>{
    if(!everything)return;
    market=pick.value;data=everything.filter(test(market));
    country=market==="All markets"?"":market;draw();
  };
})();
