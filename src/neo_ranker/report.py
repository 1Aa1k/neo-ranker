"""Single-file static HTML report."""
from __future__ import annotations

import json
from pathlib import Path

from .pipeline import flat

KEEP = ["rank", "rank_char", "rank_obs", "designation", "name", "full_name", "orbit_class", "pha", "H", "min_dv_kms",
        "min_dv_dur_d", "orbit_condition_code", "observation_window", "radar_observed",
        "diameter_km", "albedo", "spin_period_h", "tumbling", "spectral_class", "density_gcc",
        "shape_model", "scores", "flags", "links"]


def slim(r: dict) -> dict:
    d = {k: r[k] for k in KEEP}
    d["flat"] = flat(r)
    return d


def write_html(recs, meta, path: Path, top: int = 500) -> None:
    # union of each view's top N so no view is cut off by another view's ordering
    data = [slim(r) for r in recs if r["rank"] <= top or r["rank_char"] <= top or (r["rank_obs"] or top + 1) <= top]
    payload = json.dumps({"objects": data, "weights": meta["cfg"]["weights"],
                          "manifest": meta["manifest"], "n_total": len(recs)}).replace("</", "<\\/")
    path.write_text(TEMPLATE.replace("__DATA__", payload))


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>neo-ranker</title>
<style>
:root{--bg:#fff;--fg:#1b1d21;--mut:#5d6470;--line:#d9dce1;--acc:#1f4fa3;--soft:#f3f5f8;--est:#9a5b00}
@media (prefers-color-scheme:dark){:root{--bg:#14171b;--fg:#e6e8eb;--mut:#9aa2ad;--line:#2b3037;--acc:#7aa7ee;--soft:#1c2026;--est:#e0a352}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,sans-serif}
header,main{padding:12px 16px}
h1{font-size:18px;margin:0 0 4px}
p.sub{margin:0 0 10px;color:var(--mut)}
.bar{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:10px}
.bar input,.bar select{font:inherit;padding:6px 8px;border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:4px;min-width:0}
.bar input[type=search]{flex:1 1 200px}
.bar label{display:flex;align-items:center;gap:4px;color:var(--mut)}
.bar input,.bar select{min-height:44px}
.bar input[type=checkbox]{width:44px;height:44px;margin:0}
.bar input[type=number]{min-width:84px}
table{width:100%;border-collapse:collapse}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:nth-child(-n+3),td:nth-child(-n+3){text-align:left}
th{cursor:pointer;user-select:none;position:sticky;top:0;background:var(--soft);font-weight:600}
th.on::after{content:" \25BE"}th.on.asc::after{content:" \25B4"}
tbody tr{cursor:pointer}tbody tr:hover{background:var(--soft)}
.bar2{display:inline-block;height:6px;background:var(--acc);vertical-align:middle;border-radius:2px}
.na{color:var(--mut)}.est{color:var(--est)}
#panel{position:fixed;top:0;right:0;bottom:0;width:min(480px,100%);background:var(--bg);border-left:1px solid var(--line);overflow:auto;padding:16px;display:none;box-shadow:-4px 0 16px rgba(0,0,0,.15)}
#panel.open{display:block}
#panel h2{margin:0 0 2px;font-size:17px}
#panel button{float:right;font:inherit;padding:4px 14px;min-height:44px}
dl{display:grid;grid-template-columns:130px 1fr;gap:4px 10px;margin:8px 0}
dt{color:var(--mut)}dd{margin:0;overflow-wrap:anywhere}
#panel a{display:inline-block;min-height:44px;line-height:44px;padding:0 8px;min-width:44px}
.tag{font-size:13px;padding:1px 5px;border:1px solid var(--line);border-radius:3px;margin-left:4px}
.tag.estimated,.tag.modeled{color:var(--est);border-color:var(--est)}
.tag.missing{color:var(--mut)}
h3{font-size:13px;margin:14px 0 4px;text-transform:uppercase;letter-spacing:.04em;color:var(--mut)}
footer{padding:12px 16px;color:var(--mut);font-size:12px}
a{color:var(--acc)}
@media (max-width:700px){
 table,thead,tbody,tr,td{display:block;width:100%}
 thead{display:none}
 tr{border:1px solid var(--line);border-radius:6px;margin-bottom:8px;padding:6px 8px}
 td{border:0;padding:2px 0;white-space:normal;text-align:left!important;display:flex;justify-content:space-between;gap:10px}
 td::before{content:attr(data-l);color:var(--mut)}
 dl{grid-template-columns:110px 1fr}
}
</style></head><body>
<header><h1>neo-ranker</h1>
<p class="sub">Near-Earth asteroids ranked as study and mining targets. Scores are 0-1. Best target fills unknown inputs with neutral priors (marked ~); best characterised counts unknown as zero; needs observation lists low-dv rocks with no class and no spin. Click a row for sources.</p>
<div class="bar">
<select id="view"><option value="target">Best target</option><option value="char">Best characterised</option><option value="obs">Needs observation</option></select>
<input id="q" type="search" placeholder="Filter by name, designation, class">
<select id="cls"><option value="">Any class</option><option value="known">Class known</option><option value="unknown">Class unknown</option></select>
<select id="shape"><option value="">Any shape model</option><option value="1">Has shape model</option></select>
<label><input id="notumb" type="checkbox"> Hide tumblers</label>
<label>Max dv <input id="dv" type="number" step="0.5" min="0" placeholder="km/s"></label>
<span id="count" class="na" style="align-self:center"></span></div></header>
<main><table id="t"><thead><tr id="hd"></tr></thead><tbody></tbody></table></main>
<button id="more" hidden style="margin:12px 16px;min-height:44px">Show 100 more</button>
<aside id="panel" aria-label="Detail"></aside>
<footer id="foot"></footer>
<script>
const D=__DATA__;
const RK={target:r=>r.rank,char:r=>r.rank_char,obs:r=>r.rank_obs};
const COLS=[["rank","#",r=>RK[view()](r)],["designation","Designation",r=>r.designation],["name","Name",r=>r.name||""],
["composite","Score",r=>view()==="char"?r.scores.characterised:r.scores.target],["reachability","Reach",r=>r.scores.reachability],
["resource","Resource",r=>view()==="target"?r.scores.target_resource:r.scores.resource],["mineability","Mine",r=>view()==="target"?r.scores.target_mineability:r.scores.mineability],
["data_quality","Conf",r=>r.scores.confidence],["dv","dv km/s",r=>r.min_dv_kms.value],
["diam","D km",r=>r.diameter_km.value],["spin","Spin h",r=>r.spin_period_h.value],
["cls","Class",r=>r.spectral_class.value||""]];
let sortK="rank",asc=true;
const $=s=>document.querySelector(s);
const view=()=>$("#view").value;
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const f=(v,n=2)=>v==null?'<span class="na">n/a</span>':(typeof v==="number"?+v.toPrecision(n+1):esc(v));
function sc(v){return v==null?'<span class="na">n/a</span>':'<span style="white-space:nowrap">'+v.toFixed(2)+' <span class="bar2" style="width:'+Math.round(v*40)+'px"></span></span>'}
function cell(c,r){const k=c[0];
 if(k==="resource"||k==="mineability"){const pr=view()==="target"&&r.scores.priors_used.includes(k);return sc(c[2](r))+(pr?'<span class="na" title="neutral prior, not measured"> ~</span>':'')}
 if(["composite","reachability","data_quality"].includes(k))return sc(c[2](r));
 if(k==="diam"){const x=r.diameter_km;return x.value==null?f(null):'<span class="'+(x.basis==="estimated"?"est":"")+'">'+f(x.value,2)+(x.basis==="estimated"?"*":"")+'</span>'}
 if(k==="name")return esc(r.name||"")||'';
 return f(c[2](r),3)}
$("#hd").innerHTML=COLS.map((c,i)=>'<th data-k="'+c[0]+'">'+esc(c[1])+'</th>').join("");
$("#hd").onclick=e=>{const k=e.target.dataset.k;if(!k)return;if(sortK===k)asc=!asc;else{sortK=k;asc=true}draw()};
["q","cls","shape","notumb","dv","view"].forEach(i=>$("#"+i).addEventListener("input",draw));
function rows(){const q=$("#q").value.toLowerCase(),cl=$("#cls").value,sh=$("#shape").value,nt=$("#notumb").checked,dv=parseFloat($("#dv").value);
 let a=D.objects.filter(r=>{
  if(view()==="char"?r.rank_char==null:view()==="obs"&&r.rank_obs==null)return false;
  if(q&&!((r.designation+" "+(r.name||"")+" "+(r.spectral_class.value||"")).toLowerCase().includes(q)))return false;
  if(cl==="known"&&r.spectral_class.value==null)return false;
  if(cl==="unknown"&&r.spectral_class.value!=null)return false;
  if(sh&&!r.shape_model.value)return false;
  if(nt&&r.tumbling.value==="tumbling")return false;
  if(!isNaN(dv)&&r.min_dv_kms.value>dv)return false;return true});
 const col=COLS.find(c=>c[0]===sortK)[2];
 a.sort((x,y)=>{const u=col(x),v=col(y);if(u==null&&v==null)return 0;if(u==null)return 1;if(v==null)return -1;
  const d=typeof u==="number"?u-v:String(u).localeCompare(String(v));return asc?d:-d});return a}
let LIM=100;
function draw(){if(draw.v!==view()){draw.v=view();sortK="rank";asc=true;LIM=100}const all=rows(),a=all.slice(0,LIM);
 document.querySelectorAll("#hd th").forEach(t=>{t.className=t.dataset.k===sortK?"on"+(asc?" asc":""):""});
 $("tbody").innerHTML=a.map(r=>'<tr data-i="'+esc(r.designation)+'">'+COLS.map(c=>'<td data-l="'+esc(c[1])+'">'+cell(c,r)+'</td>').join("")+'</tr>').join("");
 $("#count").textContent=a.length+" of "+all.length+" shown ("+D.n_total+" ranked)";
 $("#more").hidden=all.length<=LIM}
$("#more").onclick=()=>{LIM+=100;draw()};
$("tbody").onclick=e=>{const tr=e.target.closest("tr");if(!tr)return;open_(D.objects.find(r=>r.designation===tr.dataset.i))};
function fld(label,x,unit){const v=x.value;const b=x.basis;
 return '<dt>'+label+'</dt><dd>'+(v==null?'<span class="na">missing</span>':esc(typeof v==="number"?+v.toPrecision(5):v)+(unit?" "+unit:""))+
 ' <span class="tag '+b+'">'+b+'</span>'+(x.source?'<br><span class="na">'+esc(x.source)+(x.note?': '+esc(x.note):'')+'</span>':(x.note?'<br><span class="na">'+esc(x.note)+'</span>':''))+'</dd>'}
function open_(r){const s=r.scores,L=r.links,p=$("#panel");
 const est=[r.diameter_km,r.spin_period_h,r.tumbling,r.spectral_class,r.density_gcc,r.min_dv_kms].filter(x=>["estimated","modeled","computed"].includes(x.basis));
 p.innerHTML='<button onclick="$(\'#panel\').classList.remove(\'open\')">Close</button><h2>'+esc(r.name||r.designation)+'</h2><div class="na">'+esc(r.full_name||"")+' &middot; rank '+r.rank+' &middot; '+esc(r.orbit_class||"")+(r.pha?" &middot; PHA":"")+'</div>'+
 '<h3>Scores</h3><dl><dt>Best target</dt><dd>'+s.target.toFixed(3)+' <span class="na">(rank '+r.rank+(s.priors_used.length?'; neutral prior used for '+s.priors_used.join(", "):'; no priors used')+')</span></dd>'+
 '<dt>Best characterised</dt><dd>'+s.characterised.toFixed(3)+' <span class="na">(rank '+r.rank_char+'; unknown counts as 0)</span></dd>'+
 '<dt>Confidence</dt><dd>'+s.confidence.toFixed(2)+' <span class="na">(fraction of 7 key fields measured)</span></dd>'+
 ["reachability","resource","mineability"].map(k=>'<dt>'+k+'</dt><dd>'+(s[k]==null?'<span class="na">unknown'+(k==="reachability"?'':'; prior '+s["target_"+k].toFixed(2)+' in best target')+'</span>':s[k].toFixed(3)+' x weight '+D.weights[k])+'</dd>').join("")+
 '<dt>mineability parts</dt><dd>size '+(s.parts.size==null?"n/a":s.parts.size.toFixed(2))+', spin '+(s.parts.spin==null?"n/a":s.parts.spin.toFixed(2))+', tumbling '+(s.parts.tumbling==null?"n/a":s.parts.tumbling.toFixed(2))+'</dd></dl>'+
 (r.flags.length?'<h3>Flags</h3><div>'+r.flags.map(x=>'<span class="tag">'+esc(x)+'</span>').join(" ")+'</div>':'')+
 '<h3>Fields</h3><dl>'+fld("Min dv",r.min_dv_kms,"km/s")+fld("Diameter",r.diameter_km,"km")+fld("Spin period",r.spin_period_h,"h")+fld("Tumbling",r.tumbling)+fld("Spectral class",r.spectral_class)+fld("Density",r.density_gcc,"g/cm3")+fld("Albedo",r.albedo)+fld("H",r.H,"mag")+fld("Orbit cond. code",r.orbit_condition_code)+
 '<dt>Shape model</dt><dd>'+(r.shape_model.value?'yes':'none found')+' <span class="na">'+esc(r.shape_model.note||"")+'</span></dd>'+
 '<dt>Trip window</dt><dd>'+esc((r.observation_window||[]).join(" to "))+' <span class="na">(NHATS observation window of the min-dv trajectory)</span></dd></dl>'+
 '<h3>Estimated or modeled here</h3><div>'+(est.length?est.map(x=>esc((x.note||x.source||""))).filter(Boolean).map(x=>'<div class="est">'+x+'</div>').join(""):'<span class="na">Nothing in the headline fields is estimated.</span>')+'</div>'+
 '<h3>Sources</h3><div>'+[["JPL SBDB",L.sbdb],["JPL NHATS API",L.nhats],["DAMIT",L.damit],["LCDB",L.lcdb]].filter(x=>x[1]).map(x=>'<div><a href="'+esc(x[1])+'" rel="noopener">'+x[0]+'</a></div>').join("")+'</div>';
 p.classList.add("open")}
document.addEventListener("keydown",e=>{if(e.key==="Escape")$("#panel").classList.remove("open")});
$("#foot").innerHTML="Data: JPL SBDB, JPL NHATS, LCDB, DAMIT. Fetched: "+Object.entries(D.manifest).map(([k,v])=>esc(k)+" "+esc(v.fetched)).join(", ")+". * = diameter estimated from H. Method: SCORING.md.";
draw();
{const h=parseInt(location.hash.slice(1));const o=D.objects.find(r=>r.rank===h);if(o)open_(o)}
</script></body></html>"""
