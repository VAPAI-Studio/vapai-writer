"""Export a completed blind round for offline voting. No browser network access needed."""

import base64
import json
import sys
from pathlib import Path

from app.services.treatments import SIGNALS
from app.services.screenplays import digest

PAGE = r"""<!DOCTYPE html>
<html lang="es-AR"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Lo tuyo, lo mío · Cinco tratamientos</title>
<style>
:root{--ink:#20271f;--green:#1b5746;--ash:#5a6059;--line:#d8d8cb;--paper:#faf9f2;--gold:#dbf288}
*{box-sizing:border-box} body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.52 system-ui,sans-serif}
header{border-bottom:1px solid var(--line);padding:18px 0}
main,header>div,footer{margin:auto;width:min(1120px,92vw)}
.bar,nav,.row{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.tag,.micro{font:650 11px/1.5 system-ui;letter-spacing:.12em;text-transform:uppercase}
.logo{font-weight:800;letter-spacing:.035em;font-size:15px}
.logo span{font-weight:450;letter-spacing:0;color:var(--green)}
.hero{margin:36px 0 30px}h1,h2{font:normal 60px/1.07 Georgia,serif;letter-spacing:-.045em;margin:8px 0}
h1{font-size:clamp(42px,6vw,72px)}h2{font-size:34px}
.grid{display:grid;grid-template-columns:minmax(0,1fr) 310px;gap:clamp(22px,5vw,74px);align-items:start}
nav{justify-content:flex-start;border-bottom:1px solid var(--line);padding-bottom:16px}
button,summary,input,label{cursor:pointer}button{font:600 14px system-ui;border:1px solid #c6cbbb;background:transparent;color:var(--ink);padding:11px 16px;border-radius:7px}
button:hover{background:#e9eedc}button:focus-visible,summary:focus-visible,textarea:focus-visible{outline:3px solid #aa6a18;outline-offset:3px}
button[aria-pressed=true],.primary{background:var(--green);border-color:var(--green);color:white}
button:disabled{opacity:.42;cursor:default}button.primary:hover{background:#174736}
nav button{min-width:49px;font-size:17px}nav span{margin-left:auto;color:var(--ash)}
aside{background:#e9ecdf;padding:24px;border-radius:11px}
aside p,.small,footer,.row span{color:var(--ash);font-size:14px}
#text{font:21px/1.62 Georgia,serif;max-width:66ch;white-space:pre-line;margin:22px 0}
#text p{margin:0 0 1em}
#mark{color:var(--green);margin:24px 0 0}#votes{display:flex;gap:7px;flex-wrap:wrap;margin:18px 0}
#votes button{flex:1;padding:10px 12px}
summary{font-size:14px;font-weight:620;color:var(--green)}details{margin:14px 0}#brief{white-space:pre-line;font-size:15px;max-width:74ch}
label{display:flex;align-items:start;gap:8px;font-size:14px;margin:12px 0}input{accent-color:var(--green);margin:5px 0 0}
textarea{width:100%;resize:vertical;background:var(--paper);border:1px solid var(--line);padding:12px;font:14px system-ui;border-radius:6px}
aside .primary,#download{width:100%;margin-top:12px}#myChoice{font-weight:700;color:var(--green)}
#out{border-top:1px solid var(--line);margin-top:28px;padding-top:18px}
#out p{max-width:75ch}#out h3{font-size:17px;margin-bottom:4px}
#out details{border-bottom:1px solid var(--line);padding:10px 0}#out summary{font-size:16px}
footer{margin:46px auto 24px;border-top:1px solid var(--line);padding:18px 0}
@media(max-width:805px){.grid{grid-template-columns:1fr}.hero{margin:24px 0}#text{font-size:19px}nav span{display:none}
nav{position:sticky;top:0;padding:10px 0;background:var(--paper);z-index:1}nav button{min-width:0;flex:1}#mark{scroll-margin-top:80px}header .tag{font-size:10px}}
@media print{aside,nav,.row,footer{display:none}.grid{display:block}}
</style></head>
<body><header><div class="bar"><div class="logo">VAPAI <span>Writer</span></div><span class="tag" id="mode">Lectura a ciegas</span></div></header>
<main><div class="hero"><div class="micro">Comedia negra matrimonial &nbsp; / &nbsp; 4 min</div>
<h1>Lo tuyo, lo mío</h1><div>Una premisa, cinco tratamientos. ¿Cuál llevarías a rodaje?</div>
<details><summary>Ver la consigna original</summary><p id="brief"></p></details></div>
<div class="grid"><section><nav id="nav" aria-label="Tratamientos"></nav>
<div class="tag" id="mark"></div><article id="text" aria-live="polite"></article>
<div class="row"><button id="prev">← Anterior</button><button id="next">Siguiente →</button></div>
</section><aside id="panel"><div class="tag">Tu lectura</div><h2>Mi voto</h2>
<p>Elegí una letra, empate o ninguna. Podés cambiar de opinión hasta confirmar.</p>
<div id="votes"></div><details id="why"><summary>Qué me convenció · opcional</summary><div id="signals"></div></details>
<textarea aria-label="Notas" id="note" rows="4" maxlength="1000" placeholder="Qué conservarías o cambiarías…"></textarea>
<p id="myChoice" role="status"></p><button class="primary" id="lock">Confirmar voto</button>
<button id="download" hidden>Descargar mi voto</button><button id="reveal" class="primary" hidden>Ver resultados</button>
<p id="privacy">El voto se guarda en este navegador. El archivo de descarga incluye tus notas y los cinco textos para importarlos en Writer.</p>
</aside></div><section id="out" hidden></section></main>
<footer>VAPAI Writer · Prueba de desarrollo 03 · El voto queda en tu dispositivo hasta que decidas compartirlo.</footer>
<script>
const book=__DATA__;
const sealed="__RESULTS__";
const el=k=>document.getElementById(k),letters="ABCDE",storeKey="writer-03-"+book.fingerprint;
let state={index:0,choice:"",signals:[],note:"",locked:false,open:false};
try{Object.assign(state,JSON.parse(localStorage.getItem(storeKey)||"{}"))}catch{}
const save=()=>{try{localStorage.setItem(storeKey,JSON.stringify(state))}catch{el("privacy").textContent="Almacenamiento local desactivado. Descargá tu voto antes de cerrar."}};
function add(parent,tag,text){const node=document.createElement(tag);node.textContent=text;parent.appendChild(node);return node}
function view(i,scroll=false){
 state.index=i;el("mark").textContent="Tratamiento "+letters[i]+"   /   "+book.texts[i].split(/\s+/).length+" palabras";
 el("text").replaceChildren();for(const p of book.texts[i].split(/\n+/))if(p.trim())add(el("text"),"p",p);
 [...el("nav").querySelectorAll("button")].forEach((b,j)=>b.setAttribute("aria-pressed",i===j));
 el("prev").disabled=i===0;el("next").textContent=i===4?"Ir a mi voto ↓":"Siguiente →";
 save();if(scroll)el("mark").scrollIntoView({block:"start"})
}
function ballot(){
 for(const b of el("votes").children){b.setAttribute("aria-pressed",b.value===state.choice);b.disabled=state.locked}
 el("why").hidden=state.choice.length>1;
 el("signals").querySelectorAll("input").forEach(box=>box.disabled=state.locked);
 el("myChoice").textContent=state.choice?(state.locked?"Voto confirmado · ":"Elegiste ")+state.choice:"Sin votar";
 el("lock").disabled=!state.choice;el("lock").hidden=state.locked;
 el("note").readOnly=state.locked;el("download").hidden=!state.locked;el("reveal").hidden=!state.locked||state.open;
 save()
}
function results(){
 if(!state.locked)return;
 const data=JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(sealed),c=>c.charCodeAt(0))));
 el("mode").textContent="Lectura confirmada";const out=el("out");out.replaceChildren();out.hidden=false;
 add(out,"h2","Tu voto · "+state.choice);
 for(const [i,k] of data.key.entries()){
  const d=add(out,"details","");add(d,"summary",letters[i]+"   /   "+k.route+" · "+k.model);
  add(d,"p",k.references.length?"Fichas enviadas a esta versión · "+k.references.map(r=>r.name+" ("+r.source+")").join(" · "):"Sin fichas.");
  for(const j of data.reviews)for(const finding of j.issues?.[letters[i]]||[]){
   add(d,"p",j.model+" · «"+finding.quote+"»");
   add(d,"p",finding.note)
  }
 }
 add(out,"h2","Otras lecturas");
 for(const j of data.reviews){add(out,"h3",j.model+" eligió "+j.vote);add(out,"p",j.reason)}
 if(data.collisions.length)add(out,"p","Todavía se parecen según alguna lectura · "+data.collisions.map(p=>p.join(" y ")).join(", "));
 add(out,"p","Una propuesta directa y cuatro caminos planificados con ejercicios. Cada modelo leyó los cinco textos sin autorías en un orden sorteado. Las lecturas quedaron registradas antes de tu voto.").className="small";
 state.open=true;ballot()
}
el("brief").textContent=book.brief;
[...letters].forEach((l,i)=>{const b=add(el("nav"),"button",l);b.setAttribute("aria-label","Leer "+l);b.onclick=()=>view(i,el("mark").getBoundingClientRect().top<80)});
add(el("nav"),"span","5 versiones").className="small";
for(const c of [...letters,"empate","ninguna"]){const b=add(el("votes"),"button",c);b.value=c;b.onclick=()=>{state.choice=c;ballot()}}
for(const [key,label] of Object.entries(book.labels)){const line=add(el("signals"),"label","");const box=add(line,"input","");box.type="checkbox";box.checked=state.signals.includes(key);
 box.onchange=()=>{state.signals=box.checked?[...state.signals,key]:state.signals.filter(k=>k!==key);save()};add(line,"span",label)}
el("note").value=state.note;el("note").oninput=e=>{state.note=e.target.value;save()};
el("next").onclick=()=>state.index===4?el("panel").scrollIntoView():view(state.index+1,true);
el("prev").onclick=()=>view(state.index-1,true);
el("lock").onclick=()=>{if(!state.choice)return;state.locked=true;ballot()};
el("reveal").onclick=()=>{results();el("out").scrollIntoView()};
el("download").onclick=()=>{if(!state.locked||!state.choice)return;
 const vote={schema_id:"writer-tratamientos-1",brief:book.brief,texts:book.texts,fingerprint:book.fingerprint,choice:state.choice,signals:state.choice.length===1?state.signals:[],note:state.note};
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(vote,null,2)],{type:"application/json"}));a.download="Mi-voto-Lo-tuyo-lo-mio.json";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)};
view(state.index);ballot();if(state.open)results();
</script></body></html>"""


def build(data):
    texts = [entry["text"] for entry in data["entries"]]
    assert len(texts) == 5 and data["fingerprint"] == digest(texts)
    public = dict(
        brief=data["brief"],
        texts=texts,
        fingerprint=data["fingerprint"],
        labels=SIGNALS,
    )
    hidden = dict(
        key=[
            {k: e[k] for k in ("model", "route", "references")} for e in data["entries"]
        ],
        reviews=data["reviews"],
        collisions=data["collisions"],
    )
    # The local copy hides spoilers for reading, not for adversarial inspection.
    blob = base64.b64encode(json.dumps(hidden, ensure_ascii=False).encode()).decode()
    return PAGE.replace("__RESULTS__", blob).replace(
        "__DATA__", json.dumps(public, ensure_ascii=False).replace("<", r"\u003c")
    )


if __name__ == "__main__":
    path = Path(sys.argv[2])
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(build(json.loads(Path(sys.argv[1]).read_text())))
