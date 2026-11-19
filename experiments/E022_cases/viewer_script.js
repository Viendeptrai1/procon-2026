const SCEN = [["quiet","Vắng"],["light","Nhẹ"],["mid","Vừa"],["heavy","Nặng"]];
const LAYERS = [["all","Tất cả"],["L1","L1 thật"],["L2","L2 OFAT"],["L3","L3 phủ"],["L4","L4 góc"]];
const LAYER_TXT = {L1:"L1 · map thật",L2:"L2 · đổi một yếu tố (OFAT)",L3:"L3 · phủ không gian",L4:"L4 · góc miền"};
const $ = id => document.getElementById(id);
const S3 = Math.sqrt(3);
let cur = 0, sc = "mid", mode = "one", day = 0, timer = null, layer = "all";

const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
function palette(){
  return {plain:css("--plain"),road:css("--road"),mountain:css("--mountain"),pond:css("--pond"),busy:css("--busy"),jam:css("--jam"),
          spot:css("--spot"),start:css("--start"),line:css("--hexline"),bg:css("--bg"),fg:css("--fg")};
}
function scn(m, s){ return m.sc[s] || null; }
function ext(m, s){ const o = scn(m, s); return o && o.ext.length ? o : null; }
// Tải nhiễu đầu ngày t của ô đường c: ngày t-1 cộng ngày t-2 (ngày không tồn tại tính 0). Ô không có trong bảng thì 0.
function load(o, t, c){
  if (!o) return 0;
  if (!o.idx) o.idx = new Map(o.cells.map((x,i)=>[x,i]));
  const i = o.idx.get(c);
  if (i === undefined) return 0;
  let v = 0;
  if (t-1 >= 0 && o.ext[t-1]) v += o.ext[t-1][i];
  if (t-2 >= 0 && o.ext[t-2]) v += o.ext[t-2][i];
  return v;
}
function statusOf(m, v){ return v >= m.jam ? 2 : (v >= m.busy ? 1 : 0); }

function hexPath(ctx, cx, cy, R){
  ctx.beginPath();
  for (let k=0;k<6;k++){
    const a = Math.PI/180*(60*k-30);
    const x = cx + R*Math.cos(a), y = cy + R*Math.sin(a);
    k ? ctx.lineTo(x,y) : ctx.moveTo(x,y);
  }
  ctx.closePath();
}
function geom(m, W){
  const w = W/(m.w+0.5), R = w/S3;
  return {w, R, H: R*(1.5*(m.h-1)+2)+2};
}
function center(m, g, c){
  const r = Math.floor(c/m.w), q = c%m.w;
  return [ (q + (r%2===0 ? 1 : 0.5))*g.w, g.R + r*1.5*g.R + 1 ];
}
// Hàng chẵn lệch phải nửa ô, khớp bảng hướng đi của simulator.
function draw(canvas, m, t, opts){
  const dpr = Math.min(window.devicePixelRatio||1, 2), W = opts.w;
  const g = geom(m, W), P = palette(), o = ext(m, sc);
  canvas.width = Math.round(W*dpr); canvas.height = Math.round(g.H*dpr);
  canvas.style.aspectRatio = W+" / "+g.H;
  const ctx = canvas.getContext("2d"); ctx.setTransform(dpr,0,0,dpr,0,0);
  ctx.clearRect(0,0,W,g.H);
  const col = [P.plain,P.road,P.mountain,P.pond];
  for (let c=0;c<m.cells.length;c++){
    const type = +m.cells[c]; let fill = col[type];
    if (type===1 && t!==null){ const s = statusOf(m, load(o,t,c)); if (s===1) fill=P.busy; else if (s===2) fill=P.jam; }
    const [x,y] = center(m,g,c);
    hexPath(ctx,x,y,g.R*0.98); ctx.fillStyle=fill; ctx.fill();
    if (opts.lines){ ctx.strokeStyle=P.line; ctx.lineWidth=0.6; ctx.stroke(); }
  }
  if (opts.marks){
    ctx.textAlign="center"; ctx.textBaseline="middle";
    for (const [pos,brand] of m.spots){
      const [x,y]=center(m,g,pos);
      ctx.beginPath(); ctx.arc(x,y,g.R*(opts.labels?0.62:0.5),0,6.283); ctx.fillStyle=P.spot; ctx.fill();
      if (opts.labels){ ctx.fillStyle=P.bg; ctx.font="600 "+Math.max(8,g.R*0.78)+"px Inter,system-ui,sans-serif"; ctx.fillText(brand,x,y+0.5); }
    }
    for (const pos of m.starts){
      const [x,y]=center(m,g,pos), r=g.R*(opts.labels?0.78:0.65);
      ctx.beginPath(); ctx.moveTo(x,y-r); ctx.lineTo(x+r,y); ctx.lineTo(x,y+r); ctx.lineTo(x-r,y); ctx.closePath();
      ctx.fillStyle=P.start; ctx.fill(); ctx.lineWidth=Math.max(1,g.R*0.18); ctx.strokeStyle=P.bg; ctx.stroke();
    }
  }
  return g;
}

function buildList(){
  const el = $("list"); el.innerHTML = "";
  for (const L of ["L1","L2","L3","L4"]){
    const idx = MAPS.map((m,i)=>i).filter(i=>MAPS[i].layer===L);
    if (!idx.length) continue;
    const h = document.createElement("h3"); h.dataset.layer = L;
    h.textContent = LAYER_TXT[L]+" · "+idx.length+" bản đồ";
    el.appendChild(h);
    const box = document.createElement("div"); box.className="chips"; box.dataset.layer = L;
    for (const i of idx){
      const b = document.createElement("button"); b.className="chip"; b.dataset.i=i; b.dataset.layer=L; b.setAttribute("aria-label","Bản đồ "+MAPS[i].name);
      const cv = document.createElement("canvas"); b.appendChild(cv);
      const lab = document.createElement("div"); lab.textContent = MAPS[i].name; b.appendChild(lab);
      b.addEventListener("click",()=>{ cur=i; day=0; fixScenario(); render(); });
      box.appendChild(b);
    }
    el.appendChild(box);
  }
}
function applyLayerFilter(){
  document.querySelectorAll("#list [data-layer]").forEach(e=>{ e.hidden = !(layer==="all" || e.dataset.layer===layer); });
  document.querySelectorAll("#layerSeg button").forEach(b=>b.setAttribute("aria-pressed", b.dataset.l===layer));
}
function drawThumbs(){
  document.querySelectorAll(".chip").forEach(b=>{
    const m = MAPS[+b.dataset.i];
    draw(b.querySelector("canvas"), m, null, {w:90, lines:false, marks:true, labels:false});
  });
}
function pct(x){ return x==null ? "–" : Math.round(x*100)+"%"; }
// Case chỉ có vài mức giao thông (L3 và L4 chỉ có "Vừa"): nếu mức đang chọn không có thì chuyển sang mức có.
function fixScenario(){ const m = MAPS[cur]; if (!m.sc[sc]) sc = m.sc.mid ? "mid" : Object.keys(m.sc)[0]; }

function renderFacts(m){
  const brands = new Set(m.spots.map(s=>s[1])).size;
  $("mapTitle").textContent = "Case "+m.name+" · "+m.layer;
  $("facts").innerHTML =
    "<span><b>"+m.w+"×"+m.h+"</b> ô</span><span><b>"+m.steps.length+"</b> ngày</span>"+
    "<span><b>"+m.starts.length+"</b> xe</span><span><b>"+brands+"</b> loại udon</span>"+
    "<span><b>"+m.spots.length+"</b> điểm bán</span><span>nhiên liệu <b>"+m.fuel+"</b></span>"+
    "<span>đông ≥ <b>"+m.busy+"</b>, tắc ≥ <b>"+m.jam+"</b></span>";
  $("params").innerHTML = "<span>"+m.desc+"</span>";
  const s = scn(m, sc);
  $("scTitle").textContent = s && s.ext.length
    ? "Đường đông "+pct(s.busyUp)+" (nửa đường đông nhất) · "+pct(s.busyAll)+" toàn bản đồ · ùn tắc "+pct(s.jamAll)
    : "Không có nhiễu ngoài";
}
function dayStats(m, t){
  const o = ext(m, sc); let busy=0, jam=0;
  for (const c of m.roads){ const s = statusOf(m, load(o,t,c)); if (s===1) busy++; else if (s===2) jam++; }
  return {busy,jam,roads:m.roads.length};
}
function renderOne(m){
  const D = m.steps.length; $("day").max = D-1; day = Math.min(day, D-1); $("day").value = day;
  $("dayLabel").textContent = "Ngày "+(day+1)+"/"+D;
  const W = Math.min($("stage").clientWidth || 640, 760);
  const g = draw($("big"), m, day, {w:W, lines:true, marks:true, labels:true});
  m._g = g; m._W = W;
  const st = dayStats(m, day);
  $("dayStat").innerHTML = "<span>Số bước <b>"+m.steps[day]+"</b></span><span>Thời gian <b>"+m.secs[day]+" s</b></span>"+
    "<span>Đường đông <b>"+st.busy+"</b>/"+st.roads+"</span><span>Đường ùn tắc <b>"+st.jam+"</b>/"+st.roads+"</span>";
}
function renderAll(m){
  const grid = $("allGrid"); grid.innerHTML="";
  const D = m.steps.length;
  for (let t=0;t<D;t++){
    const f = document.createElement("figure"), cv = document.createElement("canvas"), cap = document.createElement("figcaption");
    f.appendChild(cv); f.appendChild(cap); grid.appendChild(f);
    draw(cv, m, t, {w:300, lines:false, marks:true, labels:false});
    const st = dayStats(m,t);
    cap.textContent = "Ngày "+(t+1)+" · đông "+st.busy+" · tắc "+st.jam;
  }
}
function render(){
  const m = MAPS[cur];
  applyLayerFilter();
  document.querySelectorAll(".chip").forEach(b=>{
    if (+b.dataset.i===cur) b.setAttribute("aria-current","true"); else b.removeAttribute("aria-current");
  });
  document.querySelectorAll("#scSeg button").forEach(b=>{ b.setAttribute("aria-pressed", b.dataset.s===sc); b.disabled = !m.sc[b.dataset.s]; b.style.opacity = b.disabled ? .35 : 1; });
  document.querySelectorAll("#modeSeg button").forEach(b=>b.setAttribute("aria-pressed", b.dataset.m===mode));
  $("oneView").hidden = mode!=="one"; $("allView").hidden = mode!=="all";
  renderFacts(m);
  if (mode==="one") renderOne(m); else renderAll(m);
}

SCEN.forEach(([k,l])=>{
  const b=document.createElement("button"); b.dataset.s=k; b.textContent=l; b.setAttribute("aria-pressed","false");
  b.addEventListener("click",()=>{ if (MAPS[cur].sc[k]) { sc=k; render(); } }); $("scSeg").appendChild(b);
});
LAYERS.forEach(([k,l])=>{
  const b=document.createElement("button"); b.dataset.l=k; b.textContent=l; b.setAttribute("aria-pressed", k==="all");
  b.addEventListener("click",()=>{
    layer=k;
    if (k!=="all" && MAPS[cur].layer!==k){ cur = MAPS.findIndex(m=>m.layer===k); day=0; fixScenario(); }
    render();
  }); $("layerSeg").appendChild(b);
});
document.querySelectorAll("#modeSeg button").forEach(b=>b.addEventListener("click",()=>{ mode=b.dataset.m; stop(); render(); }));
$("day").addEventListener("input",e=>{ day=+e.target.value; render(); });
$("prev").addEventListener("click",()=>{ stop(); day=Math.max(0,day-1); render(); });
$("next").addEventListener("click",()=>{ stop(); day=Math.min(MAPS[cur].steps.length-1,day+1); render(); });
function stop(){ if (timer){ clearInterval(timer); timer=null; $("play").textContent="Phát"; } }
$("play").addEventListener("click",()=>{
  if (timer){ stop(); return; }
  $("play").textContent="Dừng";
  timer=setInterval(()=>{ const D=MAPS[cur].steps.length; day=(day+1)%D; render(); },900);
});
// Gợi ý khi rê chuột: toạ độ, địa hình, tải nhiễu của ô.
const NAMES=["Đồng bằng","Đường","Núi","Ao"];
$("big").addEventListener("mousemove",ev=>{
  const m=MAPS[cur], cv=$("big"), rect=cv.getBoundingClientRect(), g=m._g; if(!g) return;
  const x=(ev.clientX-rect.left)*(m._W/rect.width), y=(ev.clientY-rect.top)*(g.H/rect.height);
  let best=-1,bd=1e9;
  const row=Math.max(0,Math.min(m.h-1,Math.round((y-g.R-1)/(1.5*g.R))));
  for (let r=Math.max(0,row-1);r<=Math.min(m.h-1,row+1);r++) for (let q=0;q<m.w;q++){
    const c=r*m.w+q,[cx,cy]=center(m,g,c),d=(cx-x)**2+(cy-y)**2; if(d<bd){bd=d;best=c;}
  }
  const tip=$("tip"); if(best<0||bd>g.R*g.R*1.2){ tip.hidden=true; return; }
  const type=+m.cells[best], r=Math.floor(best/m.w), q=best%m.w;
  let txt="Hàng "+r+", cột "+q+" · "+NAMES[type];
  if(type===1){ const v=load(ext(m,sc),day,best); txt+="<br>Tải nhiễu "+v.toFixed(1)+" (đông ≥ "+m.busy+", tắc ≥ "+m.jam+")"; }
  const sp=m.spots.find(s=>s[0]===best); if(sp) txt+="<br>Điểm bán · loại "+sp[1]+" · tồn "+sp[2];
  if(m.starts.includes(best)) txt+="<br>Điểm xuất phát";
  tip.innerHTML=txt; tip.hidden=false;
  const sr=$("stage").getBoundingClientRect();
  tip.style.left=Math.min(ev.clientX-sr.left+12, sr.width-190)+"px"; tip.style.top=(ev.clientY-sr.top+12)+"px";
});
$("big").addEventListener("mouseleave",()=>{ $("tip").hidden=true; });
let rz; window.addEventListener("resize",()=>{ clearTimeout(rz); rz=setTimeout(()=>render(),150); });
matchMedia("(prefers-color-scheme: dark)").addEventListener("change",()=>{ drawThumbs(); render(); });

buildList(); drawThumbs(); fixScenario(); render();
