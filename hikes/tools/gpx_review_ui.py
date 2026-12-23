#!/usr/bin/env python3
"""Generate a local browser review page for a GPX batch report."""
import argparse
import json
import re
from pathlib import Path

def map_records(path):
    source=Path(path).read_text(encoding="utf-8")
    start=source.find("var hikes=["); end=source.find("\n];",start)
    if start<0 or end<0: raise ValueError("Could not find hikes array")
    out=[]
    for match in re.finditer(r"\{([^{}]+)\}",source[start:end]):
        obj=match.group(1)
        def field(key):
            m=re.search(r'(?:^|,)'+re.escape(key)+r':"([^"]*)"',obj)
            return m.group(1) if m else ""
        if field("name"): out.append({"id":field("id"),"name":field("name"),"location":field("loc")})
    if not out: raise ValueError("No existing hikes found")
    return out

PAGE=r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Private GPX review</title>
<style>
body{font:15px/1.5 system-ui,sans-serif;max-width:1000px;margin:28px auto;padding:0 18px}article,.notice{border:1px solid #9998;border-radius:10px;padding:16px;margin:16px 0}label{display:block;font-weight:600;margin:12px 0 5px}input,select{font:inherit;padding:8px;max-width:100%;width:620px;box-sizing:border-box}input[type=checkbox]{width:auto}button{font:inherit;padding:10px 15px;margin:12px 8px 8px 0;cursor:pointer}.muted{opacity:.75}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px}.good{color:green}.bad{color:#b44}.recs li{margin:8px 0}.recs{padding-left:22px}
</style></head><body><h1>GPX batch review</h1><p class="muted">Local-only review. Nothing is uploaded and the live map is not modified.</p>
<div class="notice"><b>AllTrails verification:</b> Search results are suggestions only. Open the trail page, verify the route and location, paste its exact URL, and tick the confirmation box. A nearby map pin is not proof of a repeat visit.</div>
<p id="summary"></p><main id="items"></main><button id="export">Export reviewed decisions (JSON)</button><span id="status"></span>
<script>
const DATA=__DATA__;
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const root=document.getElementById("items");
document.getElementById("summary").textContent=DATA.candidates.length+" GPX candidate(s), compared with "+DATA.existing_hikes.length+" existing hikes.";
DATA.candidates.forEach((c,i)=>{
 const a=document.createElement("article"), near=c.nearest_existing_hike||{};
 const searchName=c.alltrails_search_name||c.name;
 const queries=[
   {label:"Cleaned trail name (exact)",q:'site:alltrails.com/trail "'+searchName+'"'},
   {label:"Cleaned trail name (broader)",q:"site:alltrails.com/trail "+searchName},
   {label:"Cleaned name + recorded distance",q:"site:alltrails.com/trail "+searchName+" "+c.distance_miles+" miles"}
 ];
 const recs=c.alltrails_recommendations||[];
 const recHtml=recs.length?'<ol class="recs">'+recs.map(r=>'<li><b>'+esc(r.name)+'</b> <span class="muted">('+esc(r.score)+' match score)</span><br><span class="muted">'+esc(r.location)+' · map pin '+esc(r.pin_distance_km)+' km away · '+esc(r.reasons.join("; ")||"weak name/location overlap")+'</span><br>'+(r.alltrails_url?'<a target="_blank" rel="noopener" href="'+esc(r.alltrails_url)+'">Open existing AllTrails listing</a>':'No saved AllTrails URL')+'</li>').join("")+'</ol>':'<p class="muted">No existing map listing was a useful recommendation.</p>';
 const searchHtml=queries.map(q=>'<li><a target="_blank" rel="noopener" href="https://www.google.com/search?q='+encodeURIComponent(q.q)+'">'+esc(q.label)+' search</a></li>').join("");
 const options=DATA.existing_hikes.map(h=>'<option value="'+esc(h.id)+'">'+esc(h.name)+(h.location?" — "+esc(h.location):"")+"</option>").join("");
 a.innerHTML="<h2>"+(i+1)+". "+esc(c.name)+"</h2>"+
 '<p class="muted">Suggested AllTrails search name: <b>'+esc(searchName)+'</b>'+(searchName!==c.name?' · cleaned from the original GPX title':'')+'</p>'+
 '<div class="grid"><div><b>Distance:</b> '+esc(c.distance_miles)+' mi</div><div><b>Duration:</b> '+esc(c.duration_minutes??"unknown")+' min</div><div><b>Elevation gain:</b> '+esc(c.elevation_gain_m??"unknown")+' m</div><div><b>Start UTC:</b> '+esc(c.track_start_utc??"unknown")+'</div><div><b>Nearest map pin:</b> '+esc(near.name??"none")+' ('+esc(near.approx_distance_km??"?")+' km)</div></div>'+
 '<p class="muted">Source: '+esc(c.source_file)+' · Track fingerprint: '+esc(c.fingerprint)+'</p>'+
 '<h3>Ranked recommendations from your existing map</h3>'+recHtml+
 '<p class="muted">These rank saved AllTrails listings using trail-name similarity, distance from the GPX midpoint to the map pin, and recorded mileage. Scores are heuristics, not verified matches.</p>'+
 '<h3>Search for other AllTrails listings</h3><ul>'+searchHtml+'</ul>'+
 '<label>AllTrails URL (optional)</label><input type="url" id="url'+i+'" placeholder="https://www.alltrails.com/trail/...">'+
 '<label><input type="checkbox" id="verified'+i+'"> I opened this page and verified it is the correct trail and route.</label>'+
 '<label>Decision</label><select id="action'+i+'"><option value="">Choose one…</option><option value="add_new">Add as a new hike</option><option value="repeat_existing">Count as another visit to an existing hike</option><option value="leave_unchanged">Keep existing map record unchanged</option><option value="discard">Discard this GPX</option></select>'+
 '<div id="wrap'+i+'" hidden><label>Exact existing hike</label><select id="existing'+i+'"><option value="">Select existing hike…</option>'+options+'</select></div><p id="valid'+i+'" class="muted">No decision saved yet.</p>';
 root.appendChild(a);
 const action=a.querySelector("#action"+i),url=a.querySelector("#url"+i),verified=a.querySelector("#verified"+i),existing=a.querySelector("#existing"+i),wrap=a.querySelector("#wrap"+i),valid=a.querySelector("#valid"+i);
 function check(){wrap.hidden=action.value!=="repeat_existing";let ok=!!action.value&&(action.value!=="repeat_existing"||!!existing.value);if(url.value.trim()&&!/^https:\/\/(www\.)?alltrails\.com\//i.test(url.value.trim()))ok=false;if(verified.checked&&!url.value.trim())ok=false;if(url.value.trim()&&!verified.checked)ok=false;a.dataset.valid=ok?"1":"0";valid.textContent=ok?"Decision complete.":"Choose a decision; repeat visits need an existing hike. Confirmed URLs must be AllTrails links.";valid.className=ok?"good":"bad";}
 [action,url,verified,existing].forEach(x=>x.addEventListener("change",check));
});
document.getElementById("export").addEventListener("click",()=>{
 const decisions=[],missing=[];
 DATA.candidates.forEach((c,i)=>{const action=document.getElementById("action"+i).value,url=document.getElementById("url"+i).value.trim(),verified=document.getElementById("verified"+i).checked,existing=document.getElementById("existing"+i).value;if(root.children[i].dataset.valid!=="1")missing.push(i+1);decisions.push({source_file:c.source_file,fingerprint:c.fingerprint,name:c.name,decision:action,existing_hike_id:action==="repeat_existing"?existing:null,alltrails_url:url||null,alltrails_url_confirmed:verified});});
 if(missing.length){document.getElementById("status").textContent=" Complete candidate(s): "+missing.join(", ");return;}
 const out={review_version:1,source_report:DATA.report_file,created_at:new Date().toISOString(),decisions};
 const blob=new Blob([JSON.stringify(out,null,2)+"\n"],{type:"application/json"}),link=document.createElement("a");link.href=URL.createObjectURL(blob);link.download="gpx-reviewed-decisions.json";link.click();URL.revokeObjectURL(link.href);document.getElementById("status").textContent=" Exported locally; no map changes made.";
});
</script></body></html>"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",required=True,help="JSON from gpx_review.py")
    p.add_argument("--map",required=True,help="Path to hikes/index.html")
    p.add_argument("--out",default="gpx-review.html",help="HTML output; keep local")
    a=p.parse_args()
    report=json.loads(Path(a.report).read_text(encoding="utf-8"))
    data={"report_file":str(a.report),"candidates":report.get("candidates",[]),"existing_hikes":map_records(a.map)}
    payload=json.dumps(data,ensure_ascii=False).replace("</","<\\/")
    Path(a.out).write_text(PAGE.replace("__DATA__",payload),encoding="utf-8")
    print("Wrote "+a.out+"; open it in a browser to review "+str(len(data["candidates"]))+" candidate(s).")

if __name__=="__main__": main()
