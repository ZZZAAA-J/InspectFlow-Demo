'use strict';
const $=s=>document.querySelector(s);
const paths={
 home:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 records:'M5 3h14v18H5z M9 8h6 M9 12h6 M9 16h4',
 stats:'M4 20V10 M12 20V4 M20 20v-7',
 device:'M5 5h14v14H5z M9 9h6v6H9z M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3',
 sun:'M12 7a5 5 0 1 0 .01 0 M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4M18 18l1.4 1.4M5 19l1.4-1.4M18 6l1.4-1.4',
 moon:'M21 13A9 9 0 0 1 11 3a9.2 9.2 0 1 0 10 10Z',
 refresh:'M20 10A8.5 8.5 0 0 0 5 6L3 9m0-6v6h6m-5 5a8.5 8.5 0 0 0 15 4l2-3m0 6v-6h-6',
 total:'M3 8V4h5m8 0h5v4M3 16v4h5m8 0h5v-4M3 12h18',
 ok:'M12 2a10 10 0 1 0 .01 0 M7.5 12l3 3 6-6',
 ng:'M12 2a10 10 0 1 0 .01 0 M12 7v6m0 3v.4',
 rate:'M5 19 19 5 M7 4a3 3 0 1 0 .01 0 M17 14a3 3 0 1 0 .01 0',
 arrow:'M5 12h14m-6-6 6 6-6 6'
};
const icon=k=>`<svg class="ico" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="${paths[k]}"/></svg>`;
const names={home:'检测总览',records:'检测记录',stats:'统计分析',device:'设备信息'};
const colors={blue:['深蓝','#4185ff'],cream:['奶油','#f5dc99'],green:['绿色','#19b682'],mint:['薄荷绿','#89e3c4'],orange:['橙色','#ff934b'],pink:['粉色','#f69ac8'],purple:['紫色','#a28afa'],red:['红色','#ef5d67'],skyblue:['浅蓝','#75c6ff'],yellow:['黄色','#f9d44b'],unknown:['未知','#8997a7']};
const labels={notch:'缺口',spot:'污渍',crease:'折痕',unknown:'未知'};
const faults=[['notch','blue'],['spot','gold'],['crease','violet'],['unknown','slate']];
const series=[['totalCount','总数','blue'],['okCount','合格','teal'],['ngCount','不合格','red']];
const esc=v=>String(v??'—').replace(/[&<>"']/g,s=>'&#'+s.charCodeAt(0)+';');
const fmt=v=>v==null?'—':Number(v).toLocaleString('zh-CN',{maximumFractionDigits:2});
const date=v=>esc(v?.replace('T',' ').slice(0,19));
const color=v=>Object.hasOwn(colors,v)?`<i class="swatch" style="background:${colors[v][1]}"></i>${colors[v][0]}`:esc(v);
const defect=v=>v?v.split(',').map(k=>Object.hasOwn(labels,k)?labels[k]:esc(k)).join('、'):'—';
const pill=v=>`<span class="pill" style="color:var(--${v==='OK'?'teal':'red'})"><i class="dot"></i>${esc(v)}</span>`;
const section=(title,extra='')=>`<div class="section"><h2>${title}</h2>${extra}</div>`;
const table=(heads,body)=>`<div class="scroll"><table><thead><tr>${heads.map(x=>'<th>'+x+'</th>').join('')}</tr></thead><tbody>${body||`<tr><td colspan="${heads.length}" class="empty">暂无匹配记录</td></tr>`}</tbody></table></div>`;
const screenEl=$('#screen');
let page=1,size=10,filterColor='',result='',rows=[],route='',trend=[],request;
const hidden=new Set();
$('nav').innerHTML=Object.entries(names).map(([k,v])=>`<a href="#${k}">${icon(k)}${v}</a>`).join('');
function themeButton(){
 const dark=document.documentElement.dataset.theme==='dark';
 const btn=$('#theme');
 btn.innerHTML=icon(dark?'sun':'moon');
 btn.title=dark?'切换浅色主题':'切换深色主题';
 btn.setAttribute('aria-label',btn.title);
}
themeButton();
$('#theme').onclick=()=>{
 const root=document.documentElement;
 root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';
 try{localStorage.inspectTheme=root.dataset.theme}catch{}
 themeButton();
};
$('#refresh').innerHTML=icon('refresh')+'刷新数据';
function line(points){
 return points.map(([x,y],i)=>{
  if(!i)return 'M'+x+' '+y;
  const [px,py]=points[i-1],mid=(x+px)/2;
  return 'C'+[mid,py,mid,y,x,y].join(' ');
 }).join(' ');
}
function spark(values,k,tone){
 const top=Math.max(1,...values);
 const path=line(values.map((v,i)=>[i*16,33-29*v/top]));
 return `<svg class="spark" viewBox="0 0 96 38" preserveAspectRatio="none" aria-hidden="true" style="color:var(--${tone})"><defs><linearGradient id="s${k}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".25"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs><path d="${path}V38H0Z" fill="url(#s${k})"/><path d="${path}" fill="none" stroke="currentColor" stroke-width="2"/></svg>`;
}
function metrics(o){
 return '<div class="metrics">'+[['total','累计检测','totalCount','blue'],['ok','合格数量','okCount','teal'],['ng','不合格数量','ngCount','red'],['rate','合格率','passRate','violet']].map(([k,title,key,tone])=>{
 const values=trend.map(d=>k==='rate'?(d.totalCount?d.okCount/d.totalCount:null):d[key]);
 const chart=k==='rate'?'<div class="ratebar"><i style="width:'+Number(o.passRate||0)+'%"></i></div>':spark(values,k,tone);
 return `<div class="card metric" style="--accent:var(--${tone})"><label><span class="tile">${icon(k)}</span>${title}</label><strong>${k==='rate'&&o[key]!=null?Number(o[key]).toFixed(2)+'<small>%</small>':fmt(o[key])}</strong><div title="${k==='rate'?'累计合格率':'近七天趋势'}">${chart}</div></div>`;
 }).join('')+'</div>';
}
function charts(d){
 const sum=faults.reduce((a,[k])=>a+d[k+'Count'],0);
 let offset=0;
 const arcs=faults.map(([k,t])=>{
  const pct=sum?100*d[k+'Count']/sum:0;
  const arc=pct?`<circle r="40" cx="50" cy="50" fill="none" stroke="var(--${t})" stroke-width="12" pathLength="100" stroke-dasharray="${pct-(pct===100?0:Math.min(.65,pct/4))} 100" stroke-dashoffset="-${offset}"/>`:'';
  offset+=pct;return arc;
 }).join('');
 const legend=series.map(([key,label,t])=>`<button data-line="${key}" aria-pressed="${!hidden.has(key)}"><i style="background:var(--${t})"></i>${label}</button>`).join('');
 return `<div class="charts"><section class="card">${section('近七天检测趋势','<div class="legend">'+legend+'</div>')}<div class="plot"></div></section>
 <section class="card">${section('缺陷分布','<small>不合格 '+fmt(d.totalNgCount)+' 张</small>')}
 <div class="donut"><div class="ring" title="同一张卡纸可包含多种缺陷"><svg viewBox="0 0 100 100"><circle r="40" cx="50" cy="50" fill="none" stroke="var(--edge)" stroke-width="12"/>${arcs}</svg><div><b>${fmt(sum)}</b><small>标签计次</small></div></div>
 <div class="keys">${faults.map(([k,t])=>`<div class="row"><span><i class="dot" style="color:var(--${t})"></i>${labels[k]}</span><b>${fmt(d[k+'Count'])}</b><small>${sum?(100*d[k+'Count']/sum).toFixed(1)+'%':'—'}</small></div>`).join('')}</div></div></section></div>`;
}
function draw(){
 const el=$('.plot');
 if(!el||!trend.length)return;
 const w=el.clientWidth,h=el.clientHeight,bottom=h-30;
 const active=series.filter(([k])=>!hidden.has(k));
 const max=Math.max(1,...trend.flatMap(d=>active.map(([k])=>d[k])));
 const step=Math.ceil(max/4);
 const left=15+String(step*4).length*7;
 const x=i=>left+(w-left-22)*i/Math.max(1,trend.length-1);
 const y=v=>bottom-(bottom-14)*v/(step*4);
 let svg='';
 for(let j=0;j<=4;j++){
  const n=j*step;
  svg+=`<path d="M${left} ${y(n)}H${w-20}" stroke="var(--grid)" stroke-dasharray="4 4"/><text text-anchor="end" x="${left-9}" y="${y(n)+4}">${n}</text>`;
 }
 for(const [k,,tone] of active){
  const points=trend.map((d,i)=>[x(i),y(d[k])]);
  const path=line(points);
  svg+=`<g style="color:var(--${tone})"><defs><linearGradient id="${tone}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".18"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs><path d="${path}V${bottom}H${left}Z" fill="url(#${tone})"/><path d="${path}" fill="none" stroke="currentColor" stroke-width="2.6"/>${points.map(([u,v])=>`<circle cx="${u}" cy="${v}" r="3.5" fill="var(--panel)" stroke="currentColor" stroke-width="2"/>`).join('')}</g>`;
 }
 const dx=x(1)-left;
 trend.forEach((d,i)=>{
  const caption=active.map(([k,l])=>l+' '+d[k]).join('，');
  svg+=`<text x="${x(i)}" y="${h-5}" text-anchor="middle">${esc(d.date.slice(5).replace('-','/'))}</text><rect tabindex="0" aria-label="${esc(d.date+' '+caption)}" data-index="${i}" x="${x(i)-dx/2}" width="${dx}" height="${h}" fill="transparent"/>`;
 });
 el.innerHTML='<svg>'+svg+'</svg><div class="tip" hidden></div>';
 const tip=el.querySelector('.tip');
 el.querySelectorAll('rect').forEach(rect=>{
  rect.onfocus=rect.onpointerenter=()=>{
   const i=+rect.dataset.index,d=trend[i];
   tip.innerHTML=esc(d.date)+active.map(([k,l,t])=>`<div><i class="dot" style="color:var(--${t})"></i>${l}　${fmt(d[k])}</div>`).join('');
   tip.hidden=false;tip.style.top='10px';tip.style.left=Math.max(0,Math.min(x(i)+8,w-tip.offsetWidth))+'px';
  };
  rect.onblur=rect.onpointerleave=()=>tip.hidden=true;
 });
}

function records(){
 return table(['记录编号','检测时间','设备编号','卡纸颜色','检测结果','缺陷类型','检测耗时','操作'],rows.map((r,i)=>`<tr><td class="muted">#${esc(r.id)}</td><td>${date(r.createdAt)}</td><td>${esc(r.deviceId)}</td><td>${color(r.color)}</td><td>${pill(r.result)}</td><td>${defect(r.defect)}</td><td>${fmt(r.processTime)} ms</td><td><button class="link" data-row="${i}">详情</button></td></tr>`).join(''));
}
const options=(items,current)=>Object.entries(items).map(([k,v])=>`<option value="${esc(k)}" ${String(current)===k?'selected':''}>${esc(v)}</option>`).join('');
function historyView(p){
 return `<section class="card"><div class="filters">
 <label>卡纸颜色<select id="color">${options({'':'全部颜色',...Object.fromEntries(Object.entries(colors).map(([k,v])=>[k,v[0]]))},filterColor)}</select></label>
 <label>检测结果<select id="result">${options({'':'全部结果',OK:'合格 OK',NG:'不合格 NG'},result)}</select></label>
 <button id="reset">重置</button><small class="push">共 ${fmt(p.total)} 条记录</small>
 <a class="export" href="/api/records/export" download="inspection.xlsx" title="导出全部记录，不受筛选和分页影响">
 <svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg>导出全部记录（Excel）</a></div>
 ${records()}
 <div class="pager"><select id="size" aria-label="每页条数">${options({10:'10 条 / 页',20:'20 条 / 页',50:'50 条 / 页'},size)}</select>
 <button class="push" id="prev" ${page===1?'disabled':''}>上一页</button>
 <small>第 ${page} / ${Math.max(1,p.pages)} 页</small>
 <button id="next" ${page>=p.pages?'disabled':''}>下一页</button></div></section>`;
}
function breakdown(data){
 return '<section class="card">'+section('颜色统计','<small>按检测数量降序</small>')+table(['卡纸颜色','检测数量','合格','不合格','合格率','合格 / 不合格'],data.map(c=>`<tr><td>${color(c.color)}</td><td>${fmt(c.totalCount)}</td><td>${fmt(c.okCount)}</td><td>${fmt(c.ngCount)}</td><td>${fmt(c.passRate)}%</td><td><div class="track"><i style="background:var(--teal);width:${+c.passRate}%"></i><i style="background:var(--red);flex:1"></i></div></td></tr>`).join(''))+'</section>';
}
function device(dev,latest){
 const mode=new Map([['AUTO','自动分拣'],['SIM','模拟分拣'],['OFF','分拣关闭']]).get(dev.mode);
 const state=dev.online?'在线':dev.lastHeartbeat?'离线':'等待首次心跳';
 const tone=dev.online?'teal':dev.lastHeartbeat?'red':'gold';
 return `<section class="card">${section('设备心跳','<small>每 5 秒刷新</small>')}<dl>
 <dt>设备编号</dt><dd>${esc(dev.deviceId)}</dd>
 <dt>在线状态</dt><dd><span class="pill" style="color:var(--${tone})"><i class="dot"></i>${state}</span></dd>
 <dt>最近心跳</dt><dd>${date(dev.lastHeartbeat)}</dd>
 <dt>${dev.online?'运行模式':'上次模式'}</dt><dd>${mode?mode+' · ':''}${esc(dev.mode)}</dd>
 <dt>待上传记录</dt><dd>${fmt(dev.pendingCount)}</dd>
 <dt>异常记录</dt><dd>${fmt(dev.failedCount)}</dd>
 </dl><small style="display:block;margin:0 22px 20px">模式和本地记录数取自最近一次心跳。</small></section>
 <section class="card">${section('本机检测统计','<small>已入库</small>')}<dl>
 <dt>累计检测</dt><dd>${fmt(dev.totalCount)}</dd>
 <dt>合格数量</dt><dd>${fmt(dev.okCount)}</dd>
 <dt>不合格数量</dt><dd>${fmt(dev.ngCount)}</dd>
 <dt>最近入库</dt><dd>${date(latest?.createdAt)}</dd><dt>最近结果</dt><dd>${latest?pill(latest.result):'—'}</dd>
 </dl></section><section class="card">${section('系统连接')}<dl><dt>后端服务</dt><dd>已连接</dd><dt>更新时间</dt><dd>${new Date().toLocaleString('zh-CN')}</dd><dt>数据来源</dt><dd>当前设备编号与全局最近一条检测记录匹配时，显示该记录。</dd></dl></section>`;
}
function showRecord(r){
 $('#detail').innerHTML=[['记录编号','#'+esc(r.id)],['事件编号',esc(r.eventId)],['设备编号',esc(r.deviceId)],['检测时间',date(r.createdAt)],['卡纸颜色',color(r.color)],['检测结果',pill(r.result)],['缺陷类型',defect(r.defect)],['检测耗时',fmt(r.processTime)+' ms']].map(([k,v])=>'<dt>'+k+'</dt><dd>'+v+'</dd>').join('');
 $('dialog').showModal();
}
$('#close').onclick=()=>$('dialog').close();
screenEl.addEventListener('click',e=>{
 const b=e.target.closest('button');
 if(!b)return;
 if(b.dataset.row!==undefined)return showRecord(rows[b.dataset.row]);
 if(b.dataset.line){
  const k=b.dataset.line;
  if(hidden.has(k))hidden.delete(k);
  else if(hidden.size<series.length-1)hidden.add(k);
  b.setAttribute('aria-pressed',String(!hidden.has(k)));draw();return;
 }
 if(b.id==='prev')page--;
 else if(b.id==='next')page++;
 else if(b.id==='reset'){page=1;result=filterColor='';}
 else return;
 load();
});
screenEl.addEventListener('change',e=>{
 const {id,value}=e.target;
 if(id==='color')filterColor=value;
 if(id==='result')result=value;
 if(id==='size')size=+value;
 page=1;load();
});
const observer=new ResizeObserver(draw);
async function load(){
 request?.abort();
 const current=new AbortController();
 request=current;
 const timer=setTimeout(()=>current.abort(),12000);
 async function api(path){
  const response=await fetch('/api/'+path,{cache:'no-store',signal:current.signal});
  if(!response.ok)throw Error(String(response.status));
  return response.json();
 }
 $('#refresh').disabled=true;
 $('#alert').hidden=true;
 screenEl.inert=true;
 try{
  let html;
  if(route==='home'||route==='stats'){
   const home=route==='home';
   const [o,t,d,data]=await Promise.all(['statistics/overview','statistics/trend','statistics/defects',home?'records/page?size=5':'statistics/colors'].map(api));
   if(current!==request)return;
   trend=t;
   if(home)rows=data.records;
   html=metrics(o)+charts(d)+(home?
    '<section class="card">'+section('最近检测 <small>　整体平均耗时 '+fmt(o.avgProcessTime)+' ms</small>','<a class="link" href="#records">查看全部'+icon('arrow')+'</a>')+records()+'</section>':
    breakdown(data)+'<section class="card">'+section('每日明细')+table(['日期','检测数量','合格','不合格','合格率'],t.map(r=>`<tr><td>${date(r.date)}</td><td>${fmt(r.totalCount)}</td><td>${fmt(r.okCount)}</td><td>${fmt(r.ngCount)}</td><td>${r.totalCount?(100*r.okCount/r.totalCount).toFixed(2)+'%':'—'}</td></tr>`).join(''))+'</section>');
  }else if(route==='records'){
   const p=await api('records/page?'+new URLSearchParams({page,size,color:filterColor,result}));
   if(current!==request)return;
   rows=p.records;html=historyView(p);
  }else{
   const [dev,p]=await Promise.all([api('device/status'),api('records/page?size=1')]);
   if(current!==request)return;
   html=device(dev,p.records.find(r=>r.deviceId===dev.deviceId));
  }
  observer.disconnect();
  screenEl.innerHTML=html;
  if($('.plot'))observer.observe($('.plot'));
  $('#network').className='online';$('#network').textContent='后端已连接';
  $('#sync').textContent='更新于 '+new Date().toLocaleTimeString('zh-CN',{hour12:false});
 }catch(error){
  if(request!==current)return;
  $('#network').textContent='请求异常';$('#network').className='';
  $('#alert').textContent='数据加载失败，请检查后端并点击刷新数据。';
  $('#alert').hidden=false;
  screenEl.innerHTML='';$('#sync').textContent='';
  console.error(error);
 }finally{
  clearTimeout(timer);
  if(request===current){screenEl.inert=false;$('#refresh').disabled=false;}
 }
}
function navigate(){
 const hash=location.hash.slice(1);
 route=Object.hasOwn(names,hash)?hash:'home';
 page=1;filterColor=result='';
 document.querySelectorAll('nav a').forEach(a=>{
  if(a.hash==='#'+route)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
 });
 document.title=names[route]+' · InspectFlow';
 $('h1').textContent=names[route];
 screenEl.innerHTML='<div class="empty">正在读取检测数据…</div>';
 window.scrollTo(0,0);load();
}
$('#refresh').onclick=load;
window.addEventListener('hashchange',navigate);
navigate();
setInterval(()=>{if(!document.hidden&&!$('dialog').open&&!$('#refresh').disabled&&route==='home')load();},30000);
function refreshDevice(){
 if(route==='device'&&!document.hidden&&!$('#refresh').disabled)load();
}
setInterval(refreshDevice,5000);
document.addEventListener('visibilitychange',refreshDevice);
