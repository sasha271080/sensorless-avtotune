# -*- coding: utf-8 -*-
"""
csv_hub.py — приём CSV с телефона по домашнему Wi-Fi и просмотр графиков.

Запуск:   python csv_hub.py            (порт 8765)
          python csv_hub.py 9000       (другой порт)

Телефон и компьютер должны быть в одной сети Wi-Fi. На телефоне открыть
адрес, который программа напечатает при запуске, выбрать CSV из «Загрузок»
и нажать «Отправить». Файлы складываются в папку csv рядом со скриптом.
Графики строятся тут же, в браузере: все серии сразу, с отключением
и цифровыми значениями под курсором.

Никаких установок и внешних библиотек: только стандартный Python 3.
"""

import json
import os
import re
import socket
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

BASE = Path(__file__).resolve().parent
DATA = BASE / "csv"
MAX_BYTES = 50 * 1024 * 1024      # один файл до 50 МБ
DEFAULT_PORT = 8765


def lan_ip() -> str:
    """Адрес компьютера в домашней сети (без реальной отправки пакетов)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def safe_name(raw: str) -> str:
    """Только имя файла, без путей; пробелы и опасные символы — в подчёркивания."""
    name = os.path.basename(unquote(raw or "").replace("\\", "/"))
    name = re.sub(r"[^\w.\- ]+", "_", name, flags=re.UNICODE).strip(" .")
    if not name:
        name = "upload.csv"
    if not name.lower().endswith(".csv"):
        name += ".csv"
    return name[:120]


def unique_path(name: str) -> Path:
    p = DATA / name
    if not p.exists():
        return p
    stem, suf = p.stem, p.suffix
    for i in range(1, 1000):
        q = DATA / f"{stem}_{i}{suf}"
        if not q.exists():
            return q
    return DATA / f"{stem}_{int(time.time())}{suf}"


HTML = r"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CSV — приём и графики</title>
<style>
:root{--bg:#0e1116;--card:#161b23;--line:#232c39;--txt:#e6edf6;--dim:#8b98a9;
      --acc:#39d3a4;--warn:#f2b73c;--bad:#ee5b5b;--blue:#6aa9ff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.45 system-ui,"Segoe UI",Roboto,sans-serif}
.wrap{max-width:1100px;margin:0 auto;padding:16px}
h1{font-size:18px;margin:0 0 2px;font-weight:650}
.sub{color:var(--dim);font-size:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-top:12px}
.drop{border:2px dashed var(--line);border-radius:12px;padding:28px 16px;text-align:center;color:var(--dim);cursor:pointer;transition:.15s}
.drop:hover,.drop.on{border-color:var(--acc);color:var(--txt);background:#121a20}
.drop b{color:var(--txt)}
.bar{height:8px;background:#0d1218;border:1px solid var(--line);border-radius:6px;overflow:hidden;margin-top:10px;display:none}
.bar i{display:block;height:100%;width:0;background:var(--acc);transition:width .15s}
.msg{margin-top:8px;font-size:12px;color:var(--dim);min-height:16px}
ul.files{list-style:none;margin:10px 0 0;padding:0}
ul.files li{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding:9px 0;border-top:1px solid var(--line)}
ul.files li:first-child{border-top:0}
.fn{flex:1;min-width:160px;overflow-wrap:anywhere}
.fn small{display:block;color:var(--dim);font-size:11px}
button,.btn{font:inherit;color:var(--txt);background:#1d2530;border:1px solid var(--line);border-radius:9px;padding:8px 12px;cursor:pointer;text-decoration:none;display:inline-block}
button.pri{background:#173a31;border-color:#2a6b57;color:#a9f0d8}
button.dng{color:#ffb3b3;border-color:#5a2b2b}
.toolbar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:10px}
.toolbar .grow{flex:1;min-width:140px;overflow-wrap:anywhere}
select,input[type=range]{font:inherit;color:var(--txt);background:#1d2530;border:1px solid var(--line);border-radius:8px;padding:6px 8px}
input[type=range]{padding:0;height:26px}
.legend{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px}
.chip{display:inline-flex;gap:6px;align-items:center;background:#1b222c;border:1px solid var(--line);border-radius:20px;padding:4px 10px;font-size:12px;color:var(--dim);cursor:pointer;user-select:none}
.chip i{width:10px;height:10px;border-radius:3px;display:inline-block}
.chip.off{opacity:.45}
.chip b{color:var(--txt);font-weight:600}
.readout{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:6px 0 8px;margin-bottom:6px;display:flex;gap:12px;flex-wrap:wrap;font-size:12px}
.readout .k{color:var(--dim)}
.readout .v{font-variant-numeric:tabular-nums;font-weight:600}
.chart{margin:6px 0 10px}
.chart .cap{display:flex;justify-content:space-between;font-size:12px;color:var(--dim);margin-bottom:2px}
.chart canvas{width:100%;height:120px;display:block;background:#0d1218;border:1px solid var(--line);border-radius:8px}
.empty{color:var(--dim);text-align:center;padding:30px 0}
.hide{display:none!important}
footer{color:var(--dim);font-size:11px;margin:16px 0 8px;text-align:center}
</style>
</head>
<body>
<div class="wrap">
  <h1>CSV с телефона <span class="sub" id="net"></span></h1>
  <div class="sub">Телефон и компьютер — в одной сети Wi-Fi. Файлы лежат в папке <b>csv</b> рядом со скриптом.</div>

  <section id="screenList">
    <div class="card">
      <div class="drop" id="drop">
        <b>Выберите CSV</b> или перетащите файл сюда<br>
        <span style="font-size:12px">на телефоне это «Загрузки» → telemetry-….csv</span>
      </div>
      <input type="file" id="file" accept=".csv,text/csv" multiple hidden>
      <div class="bar" id="bar"><i></i></div>
      <div class="msg" id="msg"></div>
    </div>
    <div class="card">
      <div class="sub" style="margin-bottom:4px">Принятые файлы</div>
      <ul class="files" id="files"><li class="empty">пока пусто</li></ul>
    </div>
  </section>

  <section id="screenView" class="hide">
    <div class="toolbar">
      <button id="back">← К списку</button>
      <span class="grow" id="viewName"></span>
      <a class="btn" id="dl" href="#">Скачать</a>
      <select id="win">
        <option value="0">Весь файл</option>
        <option value="60">60 с</option>
        <option value="20">20 с</option>
        <option value="10">10 с</option>
      </select>
      <input type="range" id="pos" min="0" max="0" value="0" step="0.1" style="min-width:160px">
    </div>
    <div class="readout" id="readout"><span class="k">наведите курсор на график</span></div>
    <div class="legend" id="legend"></div>
    <div id="charts"></div>
  </section>

  <footer>csv_hub.py · всё работает локально, интернет не нужен</footer>
</div>

<script>
var SER=[
  {k:'rpm',      label:'обороты',    unit:'об/мин', c:'#39d3a4', d:0},
  {k:'rpm_set',  label:'задание',    unit:'об/мин', c:'#7ee0c9', d:0, dash:1},
  {k:'cur_a',    label:'ток',        unit:'А',      c:'#f2b73c', d:2},
  {k:'rms_a',    label:'RMS ток',    unit:'А',      c:'#d99a2b', d:2, dash:1},
  {k:'iref_a',   label:'задание тока', unit:'А',    c:'#ffe08a', d:2, dash:1},
  {k:'cl_cur_a', label:'предел тока', unit:'А',     c:'#ee5b5b', d:2, dash:1},
  {k:'duty_pct', label:'ШИМ',        unit:'%',      c:'#6aa9ff', d:1},
  {k:'mv',       label:'напряжение', unit:'В',      c:'#b98cff', d:0},
  {k:'p_w',      label:'мощность',   unit:'Вт',     c:'#ff8f6a', d:1}
];
var $=function(i){return document.getElementById(i)};
var F=null, T0=0, enabled={}, winSec=0, winStart=0, hoverT=null, curName='';

/* ---------- список файлов ---------- */
function human(n){
  if(n<1024) return n+' Б';
  if(n<1024*1024) return (n/1024).toFixed(1)+' КБ';
  return (n/1048576).toFixed(2)+' МБ';
}
function dt(s){ return s? new Date(s).toLocaleString('ru-RU') : ''; }

function loadFiles(){
  fetch('/files',{cache:'no-store'}).then(function(r){return r.json()}).then(function(list){
    var ul=$('files'); ul.innerHTML='';
    if(!list.length){ ul.innerHTML='<li class="empty">пока пусто</li>'; return; }
    list.forEach(function(f){
      var li=document.createElement('li');
      var n=document.createElement('div'); n.className='fn';
      n.innerHTML='<b>'+esc(f.name)+'</b><small>'+human(f.size)+' · '+dt(f.mtime)+'</small>';
      var b1=document.createElement('button'); b1.className='pri'; b1.textContent='Графики';
      b1.onclick=function(){ openFile(f.name); };
      var b2=document.createElement('a'); b2.className='btn'; b2.textContent='Скачать';
      b2.href='/raw?f='+encodeURIComponent(f.name); b2.setAttribute('download',f.name);
      var b3=document.createElement('button'); b3.className='dng'; b3.textContent='Удалить';
      b3.onclick=function(){
        if(!confirm('Удалить '+f.name+'?')) return;
        fetch('/delete?f='+encodeURIComponent(f.name),{method:'POST'}).then(loadFiles);
      };
      li.appendChild(n); li.appendChild(b1); li.appendChild(b2); li.appendChild(b3);
      ul.appendChild(li);
    });
  });
}
function esc(s){ return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]}); }

/* ---------- загрузка ---------- */
function upload(file){
  var fd=new FormData(); /* не используется: шлём тело как есть */
  var xhr=new XMLHttpRequest();
  xhr.open('POST','/upload?name='+encodeURIComponent(file.name));
  xhr.upload.onprogress=function(e){
    if(e.lengthComputable){ $('bar').style.display='block'; $('bar').firstChild.style.width=(e.loaded/e.total*100).toFixed(1)+'%'; }
  };
  xhr.onload=function(){
    $('bar').style.display='none'; $('bar').firstChild.style.width='0';
    if(xhr.status===200){ $('msg').textContent='Готово: '+file.name; loadFiles(); }
    else { $('msg').textContent='Ошибка '+xhr.status+': '+xhr.responseText; }
  };
  xhr.onerror=function(){ $('bar').style.display='none'; $('msg').textContent='Нет связи с компьютером'; };
  $('msg').textContent='Отправляю '+file.name+'…';
  xhr.send(file);
}
$('drop').onclick=function(){ $('file').click(); };
$('file').onchange=function(){ for(var i=0;i<this.files.length;i++) upload(this.files[i]); this.value=''; };
['dragenter','dragover'].forEach(function(ev){ $('drop').addEventListener(ev,function(e){ e.preventDefault(); this.classList.add('on'); }); });
['dragleave','drop'].forEach(function(ev){ $('drop').addEventListener(ev,function(e){ e.preventDefault(); this.classList.remove('on'); }); });
$('drop').addEventListener('drop',function(e){ for(var i=0;i<e.dataTransfer.files.length;i++) upload(e.dataTransfer.files[i]); });

/* ---------- разбор CSV ---------- */
function parseCsv(text){
  var lines=text.replace(/\r/g,'').split('\n');
  var head=null, rows=[], skipped=0;
  for(var i=0;i<lines.length;i++){
    var s=lines[i].trim(); if(!s) continue;
    var p=s.split(',');
    if(!head){
      head=p.map(function(x){return x.trim()});
      if(head.length<2) throw new Error('не похоже на CSV с заголовком');
      continue;
    }
    /* строка с другим числом полей — почти всегда запятая вместо точки
       в числе; такие не подмешиваем, иначе все колонки съезжают */
    if(p.length!==head.length){ skipped++; continue; }
    var r=[];
    for(var k=0;k<head.length;k++){ var v=parseFloat(p[k]); r.push(isFinite(v)?v:null); }
    if(r[0]===null) continue;
    rows.push(r);
  }
  if(!rows.length) throw new Error('в файле нет строк с числами');
  return {cols:head, rows:rows, skipped:skipped};
}

function openFile(name){
  curName=name;
  $('viewName').textContent=name;
  $('dl').href='/raw?f='+encodeURIComponent(name);
  fetch('/raw?f='+encodeURIComponent(name),{cache:'no-store'}).then(function(r){
    if(!r.ok) throw new Error('файл не найден');
    return r.text();
  }).then(function(t){
    F=parseCsv(t);
    T0=F.rows[0][0];
    enabled={};
    SER.forEach(function(s){ enabled[s.k]=true; });
    winSec=0; winStart=0; hoverT=null;
    $('screenList').classList.add('hide');
    $('screenView').classList.remove('hide');
    buildLegend(); buildCharts(); drawAll(); updateReadout();
    window.scrollTo(0,0);
  }).catch(function(e){ alert('Не удалось открыть: '+e.message); });
}
$('back').onclick=function(){
  $('screenView').classList.add('hide');
  $('screenList').classList.remove('hide');
  F=null;
};

/* ---------- шкалы и отрисовка ---------- */
function idxOf(ci){ return F.cols.indexOf(ci); }
function tEnd(){ return F.rows[F.rows.length-1][0]-T0; }
function winRange(){
  var end=tEnd();
  if(!winSec) return [0, Math.max(end,0.001)];
  var s=Math.min(Math.max(winStart,0), Math.max(end-winSec,0));
  return [s, s+winSec];
}
function buildLegend(){
  var box=$('legend'); box.innerHTML='';
  SER.forEach(function(s){
    var b=document.createElement('span'); b.className='chip';
    b.innerHTML='<i style="background:'+s.c+'"></i>'+s.label+' <b></b>';
    b.onclick=function(){
      enabled[s.k]=!enabled[s.k];
      b.classList.toggle('off',!enabled[s.k]);
      buildCharts(); drawAll(); updateReadout();
    };
    if(!enabled[s.k]) b.classList.add('off');
    box.appendChild(b);
  });
}
function buildCharts(){
  var box=$('charts'); box.innerHTML='';
  SER.forEach(function(s){
    if(!enabled[s.k]) return;
    var d=document.createElement('div'); d.className='chart';
    d.innerHTML='<div class="cap"><span>'+s.label+', '+s.unit+'</span><span class="st" id="st-'+s.k+'"></span></div>'+
                '<canvas id="cv-'+s.k+'"></canvas>';
    box.appendChild(d);
  });
  var pos=$('pos');
  pos.classList.toggle('hide',!winSec);
  if(winSec){
    pos.min=0; pos.max=Math.max(tEnd()-winSec,0); pos.step=0.1;
    pos.value=Math.min(winStart, Math.max(tEnd()-winSec,0));
  }
  var w=$('win'); w.value=String(winSec);
}
function drawAll(){
  if(!F) return;
  var r=winRange(), xMin=r[0], xMax=Math.max(r[1], r[0]+0.001);
  var width=$('charts').clientWidth || 800;
  SER.forEach(function(s){
    if(!enabled[s.k]) return;
    var cv=$('cv-'+s.k); if(!cv) return;
    drawChart(cv, s, xMin, xMax, width);
  });
}
function drawChart(cv, s, xMin, xMax, cssW){
  var dpr=window.devicePixelRatio||1;
  var cssH=cv.clientHeight||120;
  cv.width=Math.max(1,Math.round(cssW*dpr));
  cv.height=Math.max(1,Math.round(cssH*dpr));
  var ctx=cv.getContext('2d');
  ctx.setTransform(dpr,0,0,dpr,0,0);
  var w=cssW, h=cssH, padL=46, padR=8, padT=6, padB=16;
  ctx.clearRect(0,0,w,h);

  var ci=idxOf(s.k); if(ci<0) return;
  var rows=F.rows, n=rows.length;
  var i0=lowerBound(xMin+T0), i1=upperBound(xMax+T0);
  if(i1<=i0){ i0=Math.max(0,i1-1); i1=Math.min(n,i0+1); }

  var mn=Infinity, mx=-Infinity;
  for(var i=i0;i<i1;i++){ var v=rows[i][ci]; if(v==null) continue; if(v<mn)mn=v; if(v>mx)mx=v; }
  if(!isFinite(mn)){ mn=0; mx=1; }
  if(mn===mx){ var d=(Math.abs(mn)||1)*0.05; mn-=d; mx+=d; }
  var padv=(mx-mn)*0.06; mn-=padv; mx+=padv;

  var X=function(t){ return padL + (t-xMin)/(xMax-xMin)*(w-padL-padR); };
  var Y=function(v){ return padT + (mx-v)/(mx-mn)*(h-padT-padB); };

  /* сетка */
  ctx.strokeStyle='#1b2430'; ctx.lineWidth=1;
  ctx.fillStyle='#8b98a9'; ctx.font='10px system-ui'; ctx.textAlign='right'; ctx.textBaseline='middle';
  for(var g=0;g<=3;g++){
    var val=mn+(mx-mn)*g/3, y=Y(val);
    ctx.beginPath(); ctx.moveTo(padL,y); ctx.lineTo(w-padR,y); ctx.stroke();
    ctx.fillText(fmt(val,s.d), padL-5, y);
  }

  /* метки времени: крайние прижимаем к краям, чтобы не обрезались */
  ctx.textBaseline='top';
  for(var k=0;k<=4;k++){
    var tt=xMin+(xMax-xMin)*k/4, xx=X(tt);
    ctx.textAlign = (k===0)?'left':((k===4)?'right':'center');
    ctx.fillText(fmt(tt, tt<10?1:0)+' с', xx, h-padB+3);
  }

  /* аварии — красные полосы */
  var ti=idxOf('trip');
  if(ti>=0){
    ctx.fillStyle='rgba(238,91,91,0.16)';
    var step=(xMax-xMin)/Math.max(w,1)*1.2;
    for(var q=i0;q<i1;q++){
      if(rows[q][ti]>0){
        var xa=X(rows[q][0]-T0);
        ctx.fillRect(xa, padT, Math.max(2, X(rows[q][0]-T0+step)-xa), h-padT-padB);
      }
    }
  }

  /* линия с прореживанием по пикселям */
  ctx.strokeStyle=s.c; ctx.lineWidth=1.4; ctx.lineJoin='round';
  if(s.dash) ctx.setLineDash([4,3]); else ctx.setLineDash([]);
  ctx.beginPath();
  var started=false, cols=Math.max(1,Math.floor(w-padL-padR));
  for(var x=0;x<cols;x++){
    var ta=xMin+(x/cols)*(xMax-xMin), tb=xMin+((x+1)/cols)*(xMax-xMin);
    var a=lowerBound(ta+T0), b=upperBound(tb+T0);
    if(b<=a) continue;
    var lo=Infinity, hi=-Infinity, any=false;
    for(var j=a;j<b;j++){ var yv=rows[j][ci]; if(yv==null) continue; if(yv<lo)lo=yv; if(yv>hi)hi=yv; any=true; }
    if(!any) continue;
    var xx2=padL+x, y1=Y(lo), y2=Y(hi);
    if(!started){ ctx.moveTo(xx2,y1); started=true; }
    ctx.lineTo(xx2,y1);
    if(y2!==y1) ctx.lineTo(xx2,y2);
  }
  ctx.stroke();
  ctx.setLineDash([]);

  /* курсор */
  if(hoverT!==null && hoverT>=xMin && hoverT<=xMax){
    var hx=X(hoverT);
    ctx.strokeStyle='rgba(230,237,246,0.55)'; ctx.lineWidth=1;
    ctx.beginPath(); ctx.moveTo(hx,padT); ctx.lineTo(hx,h-padB); ctx.stroke();
    var ri=nearest(hoverT+T0), val=rows[ri][ci];
    if(val!=null){
      ctx.fillStyle=s.c; ctx.beginPath(); ctx.arc(hx,Y(val),3,0,6.283); ctx.fill();
    }
  }

  /* статистика */
  var st=$('st-'+s.k);
  if(st){
    var sum=0,cnt=0,lo2=Infinity,hi2=-Infinity;
    for(var z=i0;z<i1;z++){ var vv=rows[z][ci]; if(vv==null) continue; sum+=vv; cnt++; if(vv<lo2)lo2=vv; if(vv>hi2)hi2=vv; }
    st.textContent=cnt? ('мин '+fmt(lo2,s.d)+' · ср '+fmt(sum/cnt,s.d)+' · макс '+fmt(hi2,s.d)) : '';
  }
}
function lowerBound(t){
  var a=0,b=F.rows.length;
  while(a<b){ var m=(a+b)>>1; if(F.rows[m][0]<t) a=m+1; else b=m; }
  return a;
}
function upperBound(t){
  var a=0,b=F.rows.length;
  while(a<b){ var m=(a+b)>>1; if(F.rows[m][0]<=t) a=m+1; else b=m; }
  return a;
}
function nearest(t){
  var i=lowerBound(t);
  if(i<=0) return 0;
  if(i>=F.rows.length) return F.rows.length-1;
  return (t-F.rows[i-1][0] <= F.rows[i][0]-t) ? i-1 : i;
}
function fmt(v,d){
  if(v==null||!isFinite(v)) return '—';
  var a=Math.abs(v);
  if(d===0||a>=1000) return String(Math.round(v));
  return v.toFixed(d).replace(/\.?0+$/,'');
}

/* ---------- курсор и окно ---------- */
function pointerT(e){
  var box=$('charts'), rect=box.getBoundingClientRect();
  var x=(e.touches?e.touches[0].clientX:e.clientX)-rect.left;
  var any=$('charts').querySelector('canvas'); if(!any) return null;
  var w=any.clientWidth||1, r=winRange();
  var padL=46,padR=8;
  var px=Math.min(Math.max(x,padL), w-padR);
  return r[0]+(px-padL)/(w-padL-padR)*(r[1]-r[0]);
}
function onMove(e){
  if(!F) return;
  var t=pointerT(e);
  if(t===null) return;
  hoverT=t; drawAll(); updateReadout();
  if(e.touches) e.preventDefault();
}
['mousemove','touchmove'].forEach(function(ev){ $('charts').addEventListener(ev,onMove,{passive:false}); });
['mouseleave','touchend'].forEach(function(ev){ $('charts').addEventListener(ev,function(){ hoverT=null; drawAll(); updateReadout(); }); });

function updateReadout(){
  var box=$('readout');
  if(!F){ box.innerHTML=''; return; }
  if(hoverT===null){ box.innerHTML='<span class="k">наведите курсор на график</span>'; return; }
  var i=nearest(hoverT+T0), parts=['<span class="k">t</span> <span class="v">'+hoverT.toFixed(2)+' с</span>'];
  SER.forEach(function(s){
    if(!enabled[s.k]) return;
    var ci=idxOf(s.k); if(ci<0) return;
    var v=F.rows[i][ci];
    parts.push('<span class="k">'+s.label+'</span> <span class="v" style="color:'+s.c+'">'+fmt(v,s.d)+' '+s.unit+'</span>');
  });
  box.innerHTML=parts.join('');
}

$('win').onchange=function(){
  winSec=parseFloat(this.value)||0;
  winStart=Math.max(tEnd()-winSec,0);
  buildCharts(); drawAll(); updateReadout();
};
$('pos').oninput=function(){
  winStart=parseFloat(this.value)||0;
  drawAll(); updateReadout();
};
window.addEventListener('resize',function(){ drawAll(); });

/* старт */
fetch('/net',{cache:'no-store'}).then(function(r){return r.json()}).then(function(j){
  $('net').textContent='· '+j.ip+':'+j.port;
}).catch(function(){});
loadFiles();
(function(){
  var m=/[?&]f=([^&]+)/.exec(location.search);
  if(m) openFile(decodeURIComponent(m[1]));
})();
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = "CsvHub/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    # ---------- служебное ----------
    def _send(self, code, ctype, body: bytes, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, "application/json; charset=utf-8",
                   json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _err(self, code, text):
        self._send(code, "text/plain; charset=utf-8", text.encode("utf-8"))

    # ---------- GET ----------
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path in ("/", "/index.html", "/view"):
            self._send(200, "text/html; charset=utf-8", HTML.encode("utf-8"))
            return
        if u.path == "/files":
            DATA.mkdir(exist_ok=True)
            items = []
            for p in sorted(DATA.glob("*.csv"), key=lambda x: x.stat().st_mtime, reverse=True):
                st = p.stat()
                items.append({"name": p.name, "size": st.st_size,
                              "mtime": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(st.st_mtime))})
            self._json(items)
            return
        if u.path == "/net":
            self._json({"ip": lan_ip(), "port": self.server.server_address[1]})
            return
        if u.path == "/raw":
            name = safe_name(q.get("f", [""])[0])
            p = DATA / name
            if not p.is_file():
                self._err(404, "файл не найден")
                return
            data = p.read_bytes()
            self._send(200, "text/csv; charset=utf-8", data,
                       {"Content-Disposition": "inline; filename*=UTF-8''" + name})
            return
        self._err(404, "не найдено")

    # ---------- POST ----------
    def do_POST(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/upload":
            name = safe_name(q.get("name", [""])[0])
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = 0
            if n <= 0:
                self._err(400, "пустое тело")
                return
            if n > MAX_BYTES:
                self._err(413, "файл больше 50 МБ")
                return
            DATA.mkdir(exist_ok=True)
            path = unique_path(name)
            left = n
            try:
                with open(path, "wb") as f:
                    while left > 0:
                        chunk = self.rfile.read(min(65536, left))
                        if not chunk:
                            break
                        f.write(chunk)
                        left -= len(chunk)
            except OSError as e:
                self._err(500, f"не удалось записать: {e}")
                return
            self._json({"ok": True, "name": path.name, "size": path.stat().st_size})
            return
        if u.path == "/delete":
            name = safe_name(q.get("f", [""])[0])
            p = DATA / name
            if p.is_file():
                p.unlink()
                self._json({"ok": True})
            else:
                self._err(404, "файл не найден")
            return
        self._err(404, "не найдено")


def main():
    port = DEFAULT_PORT
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print("Порт должен быть числом, беру", DEFAULT_PORT)
    DATA.mkdir(exist_ok=True)

    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    ip = lan_ip()
    print()
    print("  CSV-приёмник запущен")
    print(f"  на компьютере:  http://127.0.0.1:{port}")
    print(f"  на телефоне:    http://{ip}:{port}")
    print(f"  папка:          {DATA}")
    print()
    print("  Остановить — Ctrl+C")
    print()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n  остановлено")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
