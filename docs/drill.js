// Makes every chart clickable: shows the projects (or figure) behind what was tapped
function drill(heading,info,deals,url){
  let d=document.getElementById("dd");
  if(!d){d=el("dialog","",document.body);d.id="dd";d.style.maxHeight="85vh"}
  d.replaceChildren();el("h3",heading,d);if(info)el("p",info,d);
  if(url)link("Open source",url,d);
  el("button","Close",el("div","",d,"row")).onclick=()=>d.close();
  if(deals){el("small",`${deals.length} project(s)`,d);deals.slice(0,100).forEach(p=>card(p,d))}
  if(!d.open)d.showModal();
}
function clickable(config,heading){
  config.options??={};
  config.options.onHover=(e,hit)=>{if(e.native)e.native.target.style.cursor=hit.length?"pointer":"default"};
  config.options.onClick=(e,hit)=>{
    if(!hit.length)return;
    const {datasetIndex:d,index:i}=hit[0],set=config.data.datasets[d],raw=set.data[i];
    const label=config.data.labels?.[i]??set.label??"";
    const value=typeof raw==="object"?`${raw.y}`:`${raw}`;
    drill(`${heading}: ${label}`,config.note||`${set.label?set.label+": ":""}${value}`,config.drill?.(d,i),config.source);
  };
  return config;
}
