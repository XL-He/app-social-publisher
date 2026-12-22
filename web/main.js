'use strict'
const $=id=>document.getElementById(id)
const all=s=>[...document.querySelectorAll(s)]
const token=document.querySelector('meta[name=session]').content
const glyph={edit:'M13 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8M9 15l1-4 9-9 3 3-9 9-4 1Z',users:'M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2M12 7a4 4 0 1 0-8 0 4 4 0 1 0 8 0M16 3a4 4 0 0 1 0 8M18 15q4 0 4 6',history:'M3 5v5h5M3 10a9 9 0 1 1 1 7M12 7v5l4 2',save:'M4 3h13l4 4v14H3V3h1ZM7 3v6h9V3M7 21v-8h10v8',image:'M3 3h18v18H3ZM3 17l6-6 4 4 3-3 5 5M15 8h1',video:'M3 5h12v14H3zM15 10l6-4v12l-6-4',article:'M5 2h10l4 4v16H5ZM9 8h3M9 12h6M9 16h6',up:'M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6',arrow:'M4 12h16m-6-6 6 6-6 6',shield:'M12 2 3 6v5q0 7 9 11 9-4 9-11V6ZM8 12l3 3 5-6'}
all('i[data-icon]').forEach(x=>x.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="'+glyph[x.dataset.icon]+'"/></svg>')
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c])
let view='compose',kind='video',state,review,timeout,waiting=false
const data={}, nicknames={}
const names={account:'账号操作',video:'视频投稿',note:'图文发布',article:'文章草稿'}
const marks={douyin:'♪',xiaohongshu:'小红书',kuaishou:'快',bilibili:'bili',tencent:'视',weixin:'微',zhihu:'知',juejin:'掘',csdn:'C'}
const badge=p=>'<b class="badge '+p+'">'+marks[p]+'</b>'
const fields=['title','body','tags','tid']
const labels={compose:['新建发布','选择一份素材，按需分发到不同平台。'],accounts:['账号管理','在平台官方页面登录。登录状态只保存在这台电脑上。'],history:['任务记录','最近 150 条本地记录。若结果不明，请先核对平台后台。']}
function toast(s){
 clearTimeout(timeout); $('toast').textContent=s;$('toast').hidden=false
 timeout=setTimeout(()=>$('toast').hidden=true,4100)
}
async function api(route,obj={}){
 const r=await fetch('/api/'+route,{method:'POST',headers:{'X-Publisher':token,'Content-Type':'application/json'},body:JSON.stringify(obj)})
 const d=await r.json()
 if(!r.ok)throw Error(d.error||'操作失败')
 return d
}
function fail(err){
 if($('review').open){$('dialogError').textContent=err.message}
 else toast(err.message||'请检查本地服务。')
}
window.addEventListener('unhandledrejection',e=>fail(e.reason))
function navigate(page){
 view=page
 for(const key of Object.keys(labels))$(key).hidden=key!==view
 $('heading').textContent=labels[page][0];$('sub').textContent=labels[page][1];$('topactions').hidden=page!=='compose'
 all('[data-page]').forEach(b=>b.classList.toggle('on',b.dataset.page===view))
 if(page==='accounts') drawAccounts()
 if(page==='history') drawHistory()
 if(page==='compose') drawTargets()
 window.scrollTo(0,0)
}
function model(){return data[kind]??={kind,files:[],cover:'',targets:[]}}
function refreshFile(){
 const d=model(),f=d.files
 $('fileLabel').textContent=f.length?f[0].split(/[\\/]/).pop()+(f.length>1?' 等 '+f.length+' 张':''):{video:'选择本地视频',note:'选择一张或多张图片',article:'选择本地文章'}[kind]
 $('hint').textContent=f.length?'点击重新选择 · 本机文件':{video:'MP4、MOV、M4V、WebM、MKV',note:'JPG、PNG、WebP · 最多 50 张',article:'Markdown 或 HTML · 保留原文图片路径'}[kind]
 $('coverText').textContent=d.cover?.split(/[\\/]/).pop()||''
 $('coverRow').hidden=!d.cover
 $('count').textContent=$('title').value.length+' / 240'
}
function selectKind(k){
 kind=k
 const d=model()
 all('[data-kind]').forEach(b=>b.classList.toggle('on',b.dataset.kind===k))
 $('media').hidden=k==='article';$('cover').hidden=k==='note';$('articleHelp').hidden=k!=='article'
 $('path').value=d.files.join('\n');$('paths').hidden=true
 for(const f of fields)$(f).value=d[f]||''
 $('accountTip').textContent=k==='article'?'同步至草稿箱，正式发布需到各平台操作。':'可多选。未登录的账号也可以先预检。'
 refreshFile();drawTargets()
}
function drawTargets(){
 if(!state)return
 const d=model(), art=kind==='article'
 $('targets').innerHTML=state.types[kind].flatMap(p=>{
   const list=art?['article']:[...new Set([...state.accounts[p],...d.targets.filter(x=>x.platform===p).map(x=>x.account)])]
   if(!list.length)list.push('main')
   return list.map(a=>{
    const check=state.checks[art?'article/'+p:p+'/'+a]
    const sub=art?(check?.ok?check.user+' · 上次检查 '+check.at:'文章浏览器 · 待检查'):(state.accounts[p].includes(a)?a+' · '+(check?.ok?'已检查':'已保存会话'):a+' · 未登录')
    const selected=d.targets.some(t=>t.platform===p&&t.account===a)
    return '<label class="target">'+badge(p)+'<div>'+esc(state.names[p])+(art&&p==='bilibili'?'专栏':'')+'<small>'+esc(sub)+'</small></div><input type="checkbox" data-platform="'+p+'" data-alias="'+esc(a)+'" '+(selected?'checked':'')+'></label>'
   })
 }).join('')
 all('[data-platform]').forEach(c=>c.onchange=()=>{
   const platform=c.dataset.platform,account=c.dataset.alias
   if(c.checked)d.targets.push({platform,account})
   else d.targets=d.targets.filter(t=>t.platform!==platform||t.account!==account)
   drawCustom()
 })
 drawCustom()
}
function drawCustom(){
 const d=model()
 $('picked').textContent='已选 '+d.targets.length+' 个目标'
 $('bili').hidden=kind!=='video'||!d.targets.some(t=>t.platform==='bilibili')
 $('custom').innerHTML=d.targets.map((t,i)=>'<details><summary>单独编辑 · '+esc(state.names[t.platform])+' '+(kind==='article'?'':esc(t.account))+'</summary>'+
 (kind==='article'?['title']:['title','body','tags']).map(f=>'<label>'+({title:'标题',body:'正文与简介',tags:'话题标签'})[f]+'<textarea rows="'+(f==='body'?3:1)+'" data-key="'+i+'" data-field="'+f+'" placeholder="留空沿用统一内容">'+esc(t[f])+'</textarea></label>').join('')+'</details>').join('')
 all('[data-key]').forEach(x=>x.oninput=()=>{
    const item=d.targets[x.dataset.key]
    if(x.value.trim())item[x.dataset.field]=x.value
    else delete item[x.dataset.field]
 })
}
function drawAccounts(){
 if(!state)return
 $('paired').textContent='WeChatSync · '+(state.paired?'本机已配对':'需要配对')
 $('pair').textContent=state.paired?'重新配对扩展':'配对扩展'
 for(const art of [false,true]){
  const slot=$(art?'articleAccounts':'socialAccounts')
  slot.innerHTML=state.types[art?'article':'video'].map(p=>{
    const a=nicknames[p]||state.accounts[p]?.[0]||'main'
    const info=state.checks[art?'article/'+p:p+'/'+a]
    const aliases=state.accounts[p]||[]
    const desc=info?.ok?esc(info.user)+' · '+esc(info.at):(art?'待检查':aliases.length?'已保存 · '+aliases.map(esc).join('、'):'暂无会话')
    return '<div class="account">'+badge(p)+'<strong class="who">'+esc(state.names[p])+(art&&p==='bilibili'?'专栏':'')+'</strong><small>'+desc+'</small>'+
    (art?'':'<input aria-label="'+esc(state.names[p])+' 账号别名" list="list-'+p+'" id="alias-'+p+'" placeholder="账号别名" maxlength="32" value="'+esc(a)+'"><datalist id="list-'+p+'">'+aliases.map(s=>'<option value="'+esc(s)+'"></option>').join('')+'</datalist>')+
    '<button class="white" data-act="login" data-site="'+p+'">'+(art?'打开登录页':'登录')+'</button><button class="plain" data-act="check" data-site="'+p+'">检查</button></div>'
  }).join('')
  slot.querySelectorAll('[data-act]').forEach(b=>b.onclick=()=>{
    const p=b.dataset.site
    runAccount({platform:p,action:b.dataset.act,article:art,account:art?'article':$('alias-'+p).value.trim()})
  })
  slot.querySelectorAll('input').forEach(x=>x.oninput=()=>nicknames[x.id.slice(6)]=x.value)
 }
}
async function runAccount(payload){
 const r=await api('account',payload)
 if(r.opened){toast('已打开专用浏览器，请在官方页面完成登录后检查。');return}
 await update();navigate('history')
 toast(payload.action==='login'?'请在弹出窗口完成登录。':payload.action==='pair'?'请在专用浏览器中确认本机配对。':'正在检查，请保持登录窗口开启。')
}
function drawHistory(){
 $('jobs').innerHTML=state.history.map(j=>'<article class="pad"><div class="line"><h2>'+names[j.kind]+'</h2><small>'+esc(j.at)+' '+(j.running?'· 执行中':'')+'</small></div>'+
 j.items.map(x=>'<div class="row"><div><strong>'+esc(x.label)+'</strong><small>'+esc(x.title)+'</small></div><span class="'+(/^(已|登录有效)/.test(x.result)?'ok':'')+'">'+esc(x.result)+'</span></div>').join('')+
 (j.running&&j.items.length>1?'<button class="plain" data-stop="'+esc(j.id)+'">跳过剩余平台</button>':'')+'</article>').join('')||'<article class="empty"><h2>还没有任务</h2><p>账号操作和分发结果会显示在这里。</p></article>'
 all('[data-stop]').forEach(b=>b.onclick=async()=>{await api('stop',{id:b.dataset.stop});toast('当前平台完成后停止。')})
}
async function update(){
 const prev=state
 state=await api('state')
 $('online').textContent=state.installed?'服务已就绪':'请检查部署'
 $('live').textContent=state.busy?' ':''
 $('restore').hidden=!state.draft
 if(view==='history')drawHistory()
 if(prev?.busy&&!state.busy){
   if(view==='accounts')drawAccounts()
   if(view==='compose')drawTargets()
   toast('任务结束，请查看任务记录。')
 }
}
async function pick(cover){
 const d=model()
 const r=await api('pick',{kind:cover?'cover':d.kind})
 if(!r.files.length||kind!==d.kind)return
 if(cover)d.cover=r.files[0]
 else{
   d.files=r.files;$('path').value=d.files.join('\n')
   if(!d.title){d.title=d.files[0].split(/[\\/]/).pop().replace(/\.[^.]+$/,'').slice(0,240);$('title').value=d.title}
 }
 refreshFile()
}
function showReview(r){
 review=r
 const art=r.kind==='article'
 $('details').innerHTML='<p class="note">'+(art?'将上传文章和引用的图片并创建平台草稿，不公开发表。':'将按下列顺序提交作品，可能直接公开。请确认账号、可见范围和内容声明符合预期。')+'</p>'+
 '<p>'+r.files.map(esc).join('<br>')+(r.cover?'<br>封面 · '+esc(r.cover):'')+(r.inline?.length?'<br>文内图片 · '+r.inline.map(esc).join('<br>'):'')+'</p>'+
 r.targets.map(t=>'<div class="row"><strong>'+esc(t.label)+'</strong><small>'+(art?'存草稿':'直接提交')+'</small></div><p>'+esc([t.title,t.body,t.tags,t.tid?'分区 '+t.tid:''].filter(Boolean).join('\n'))+'</p>').join('')+
 (r.issues.length?'<div class="note warn">'+r.issues.map(esc).join('<br>')+'</div>':'')+
 (r.repeat?'<label><input type="checkbox" id="repeat"> 我已核对同名记录，仍要再次提交</label>':'')+'<p class="err" id="dialogError"></p>'
 $('send').textContent=r.issues.length?'前往账号管理':art?'确认上传并存草稿':'确认提交发布'
 $('send').disabled=false
 $('review').showModal()
}
$('send').onclick=async()=>{
 if(review.issues.length){$('review').close();navigate('accounts');return}
 $('send').disabled=true
 try{
   await api('submit',{ticket:review.ticket,confirm:review.kind==='article'?'draft':'publish',repeat:$('repeat')?.checked||false})
   $('review').close();await update();navigate('history')
 }finally{$('send').disabled=false}
}
$('save').onclick=async()=>{
 if(state.draft&&!confirm('用当前内容替换上次保存的本地草稿？'))return
 await api('save',model());await update();toast('已保存本地草稿和素材路径。')
}
$('restore').onclick=async()=>{
 const d=await api('load')
 if(!d.kind)return
 if((data[d.kind]?.files?.length||data[d.kind]?.title)&&!confirm('载入草稿将替换当前同类编辑内容，继续吗？'))return
 data[d.kind]=d;selectKind(d.kind)
}
$('preview').onclick=async()=>{
 $('preview').disabled=true
 try{showReview(await api('prepare',model()))}finally{$('preview').disabled=false}
}
$('review').onclose=()=>{if(location.hash)history.replaceState({},'',location.pathname)}
$('close').onclick=$('back').onclick=()=>$('review').close()
$('openBrowser').onclick=()=>runAccount({action:'open'})
$('pair').onclick=()=>runAccount({action:'pair'})
$('manual').onclick=()=>{$('paths').hidden=!$('paths').hidden;if(!$('paths').hidden)$('path').focus()}
$('path').oninput=()=>{model().files=$('path').value.split(/\r?\n/).map(x=>x.trim().replace(/^"|"$/g,'')).filter(Boolean);refreshFile()}
$('pick').onclick=()=>pick(false)
$('cover').onclick=()=>pick(true)
$('delcover').onclick=()=>{model().cover='';refreshFile()}
$('clear').onclick=()=>{model().targets=[];drawTargets()}
for(const f of fields)$(f).oninput=()=>{model()[f]=$(f).value;refreshFile()}
all('[data-page],[data-goto]').forEach(b=>b.onclick=()=>navigate(b.dataset.page||b.dataset.goto))
all('[data-kind]').forEach(b=>b.onclick=()=>selectKind(b.dataset.kind))
async function boot(){
 await update();selectKind(kind)
 if(location.hash.startsWith('#review/')){
    const r=await api('ticket',{ticket:location.hash.slice(8)})
    const first=r.targets[0]
    const targets=r.targets.map(t=>{
      const item={platform:t.platform,account:t.account}
      for(const field of ['title','body','tags'])if(t[field]!==first[field])item[field]=t[field]
      return item
    })
    data[r.kind]={kind:r.kind,files:r.files,cover:r.cover,targets,title:first.title,body:first.body,tags:first.tags,tid:r.targets.find(t=>t.tid)?.tid||''}
    selectKind(r.kind);showReview(r)
 }
 if(location.hash==='#accounts')navigate('accounts')
 setInterval(async()=>{
  if(waiting||document.hidden)return
  waiting=true
  try{await update()}catch{$('online').textContent='请刷新页面'}finally{waiting=false}
 },2500)
}
boot()
