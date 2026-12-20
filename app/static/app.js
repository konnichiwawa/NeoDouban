"use strict";
let me=null,csrf="",filter={q:"",tag:"",page:1};
const root=document.querySelector("#content"),notice=document.querySelector("#notice");
const esc=x=>String(x??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const link=(mid,title)=>`<a href="#movie/${Number(mid)}">${esc(title)}</a>`;
const stateName=s=>({want:"想看",watching:"在看",watched:"看过"}[s]||s);
const score=s=>s==null?"暂无":Number(s).toFixed(2);
function say(s,error=false){notice.textContent=s;notice.className=error?"error":"";}
async function api(path,method="GET",body){
 const resp=await fetch("/api"+path,{method,headers:{"Content-Type":"application/json","X-CSRF-Token":csrf},...(body===undefined?{}:{body:JSON.stringify(body)})});
 const data=await resp.json();if(!resp.ok)throw Error(data.error||"请求失败");return data;
}
function sessionView(){document.querySelector("#session").innerHTML=me?`你好，${esc(me.nickname)} <button type="button" class="secondary" data-op="logout">退出</button>`:'<a href="#login">登录</a> · <a href="#register">注册</a>';}
const loginHint='<p><a href="#login">登录</a> 后参与互动。</p>';
const btn=(label,op,id,extra="")=>`<button type="button" class="secondary" data-op="${op}" data-id="${Number(id)}" ${extra}>${label}</button>`;
const empty="暂无记录";
async function draw(){
 try {
 const [page,arg]=(location.hash.slice(1)||"movies").split("/");
 root.innerHTML="<p>加载中…</p>";
 if(page==="movies"){
  const [tags,movies]=await Promise.all([api("/tags"),api("/movies?"+new URLSearchParams(filter))]);
  root.innerHTML=`<h1>电影</h1><form data-form="search"><input name="q" placeholder="搜索电影名称" value="${esc(filter.q)}"><select name="tag"><option value="">全部标签</option>${tags.map(t=>`<option value="${t.id}" ${String(t.id)===filter.tag?"selected":""}>${esc(t.name)}</option>`).join("")}</select><button>搜索</button></form><div class="grid">${movies.map(m=>`<article class="card"><h3>${link(m.id,m.title)}</h3><p class="muted">${esc(m.release_year)} · ${esc(m.director)}</p><p class="rating">站内 ${score(m.average_rating)} / 5 · ${m.rating_count} 人</p><small>来源评分 ${m.source_rating??"暂无"} / 10</small></article>`).join("")||empty}</div><div class="row"><button data-op="prev" ${filter.page===1?"disabled":""}>上一页</button><span>第 ${filter.page} 页</span><button data-op="next" ${movies.length<30?"disabled":""}>下一页</button></div>`;
 }else if(page==="movie"){
  const d=await api("/movies/"+Number(arg)),m=d.movie,mine=d.reviews.find(r=>r.user_id===me?.id);
  let bars=[5,4,3,2,1].map(s=>`<div class="bar"><span>${s} 星</span><span><b style="width:${m.rating_count?m["stars_"+s]/m.rating_count*100:0}%"></b></span><small>${m["stars_"+s]} 人</small></div>`).join("");
  root.innerHTML=`<a href="#movies">← 返回电影</a><h1>${esc(m.title)} <small>${esc(m.release_year)}</small></h1><div class="panel"><p>导演：${esc(m.director)||"未知"}</p><div>${d.tags.map(t=>`<span class="chip">${esc(t.name)}</span>`).join("")}</div><p>${esc(m.synopsis)||"暂无简介"}</p><p class="rating">站内评分 ${score(m.average_rating)} / 5（${m.rating_count} 人）</p><small>豆瓣来源评分 ${m.source_rating??"暂无"} / 10</small>${bars}<small>${m.source_url?`来源：<a href="${esc(m.source_url)}" target="_blank" rel="noopener">豆瓣公开页面</a>`:""}</small></div>${me?`<section class="panel"><h2>我的记录</h2><form data-form="status" data-id="${m.id}"><label>状态<select name="status">${["want","watching","watched"].map(s=>`<option value="${s}" ${d.my_status?.status===s?"selected":""}>${stateName(s)}</option>`).join("")}</select></label><button>保存</button>${d.my_status?btn("清除状态","removeStatus",m.id):""}</form><form data-form="rating" data-id="${m.id}"><label>评分<select name="stars">${[1,2,3,4,5].map(s=>`<option ${d.my_rating?.stars===s?"selected":""}>${s}</option>`).join("")}</select></label><button>保存评分</button>${d.my_rating?btn("删除评分","removeRating",m.id):""}</form><form data-form="review" data-id="${m.id}"><textarea required name="content" maxlength="2000" placeholder="写短评">${esc(mine?.content)}</textarea><button>保存短评</button>${mine?btn("删除短评","removeReview",m.id):""}</form></section>`:loginHint}<section class="panel"><h2>全部短评</h2>${d.reviews.map(r=>`<div class="review"><strong>${esc(r.nickname)}</strong> ${r.is_imported?'<small>来源示例摘录</small>':""}<p>${esc(r.content)}</p><div class="row"><small>有用 ${r.like_count}</small>${me&&r.user_id!==me.id?btn(r.liked?"取消点赞":"有用",r.liked?"unlike":"like",r.id):""}</div></div>`).join("")||empty}</section>`;
 }else if(page==="ranking"){
  const data=await api("/ranking");root.innerHTML=`<h1>高分榜单</h1><table><thead><tr><th>排名</th><th>电影</th><th>平均分 / 5</th><th>评分人数</th></tr></thead><tbody>${data.map((r,i)=>`<tr><td>${i+1}</td><td>${link(r.id,r.title)}</td><td>${score(r.average_rating)}</td><td>${r.rating_count}</td></tr>`).join("")}</tbody></table>${data.length?"":'<p>暂无站内评分。</p>'}`;
 }else if(page==="register"||page==="login"){
  root.innerHTML=`<h1>${page==="register"?"注册":"登录"}</h1><div class="panel"><form class="stack" data-form="${page}"><label>用户名<input required name="username" maxlength="64" autocomplete="username"></label>${page==="register"?'<label>昵称<input required name="nickname" maxlength="80"></label>':""}<label>密码<input required name="password" type="password" ${page==="register"?'minlength="8" autocomplete="new-password"':'autocomplete="current-password"'} maxlength="128"></label><button>${page==="register"?"注册账号":"登录"}</button></form></div>`;
 }else if(page==="collections"){
  const data=await api("/collections");root.innerHTML=`<h1>公开片单</h1>${me?'<form data-form="collection"><input required name="title" maxlength="120" placeholder="片单名称"><input name="description" placeholder="简介"><button>创建片单</button></form>':loginHint}<div class="grid">${data.map(c=>`<div class="card"><h3><a href="#collection/${c.id}">${esc(c.title)}</a></h3><p>${esc(c.description)}</p><small>${esc(c.nickname)} · ${c.item_count} 部 · ${esc(c.created_at)}</small></div>`).join("")||empty}</div>`;
 }else if(page==="collection"){
  const d=await api("/collections/"+Number(arg)),c=d.collection,owner=me?.id===c.user_id,movies=owner?await api("/movies"):[];
  root.innerHTML=`<a href="#collections">← 全部片单</a><h1>${esc(c.title)}</h1><p>${esc(c.description)}</p><small>创建时间 ${esc(c.created_at)}</small>${owner?`<form data-form="item" data-id="${c.id}"><select name="mid" required><option value="">选择电影</option>${movies.map(m=>`<option value="${m.id}">${esc(m.title)}</option>`).join("")}</select><input name="recommendation" placeholder="推荐语"><button>添加 / 更新</button></form>${btn("删除片单","deleteCollection",c.id)}`:""}<div class="panel">${d.items.map(i=>`<div class="review"><strong>${link(i.movie_id,i.title)}</strong><p>${esc(i.recommendation)}</p>${owner?btn("移除","removeItem",i.movie_id,`data-cid="${c.id}"`):""}</div>`).join("")||empty}</div>`;
 }else if(page==="users"){
  const data=await api("/users");root.innerHTML=`<h1>用户</h1><div class="grid">${data.map(u=>`<div class="card"><h3>${esc(u.nickname)}</h3><small>@${esc(u.username)}</small><p>${me&&me.id!==u.id?btn(u.followed?"取消关注":"关注",u.followed?"unfollow":"follow",u.id):""}</p></div>`).join("")||empty}</div>`;
 }else if(page==="feed"){
  if(!me){root.innerHTML=loginHint;return}const data=await api("/feed");
  root.innerHTML=`<h1>关注动态</h1><div class="panel">${data.map(a=>`<div class="review"><strong>${esc(a.nickname)}</strong> 对 ${link(a.movie_id,a.title)} ${a.kind==="rating"?`评分：${a.stars} 星`: `发表短评：${esc(a.content)}`}<p><small>${esc(a.event_at)}</small></p></div>`).join("")||empty}</div>`;
 }else if(page==="me"){
  if(!me){root.innerHTML=loginHint;return}const d=await api("/me");
  function section(title,arr,render){return `<div class="panel"><h2>${title}</h2>${arr.map(i=>`<p>${render(i)}</p>`).join("")||empty}</div>`}
  root.innerHTML=`<h1>${esc(d.user.nickname)} 的个人主页</h1>${section("观影状态",d.statuses,r=>link(r.movie_id,r.title)+" · "+stateName(r.status))}${section("评分记录",d.ratings,r=>link(r.movie_id,r.title)+" · "+r.stars+" 星")}${section("我的短评",d.reviews,r=>link(r.movie_id,r.title)+" · "+esc(r.content))}${section("我的片单",d.collections,r=>`<a href="#collection/${r.id}">${esc(r.title)}</a>`)}${section("关注列表",d.following,r=>esc(r.nickname))}${section("粉丝列表",d.followers,r=>esc(r.nickname))}`;
 }else{location.hash="movies";}
 }catch(e){root.innerHTML='<div class="panel">页面加载失败，请检查数据库及登录状态。</div>';say(e.message,true);}
}
document.addEventListener("submit",async e=>{
 const f=e.target;if(!f.matches("form[data-form]"))return;e.preventDefault();
 const v=Object.fromEntries(new FormData(f)),id=Number(f.dataset.id);
 try{switch(f.dataset.form){
 case "search":filter={q:v.q,tag:v.tag,page:1};break;
 case "login":{const r=await api("/login","POST",v);me=r.user;csrf=r.csrf;sessionView();location.hash="movies";break}
 case "register":await api("/register","POST",v);location.hash="login";break;
 case "status":await api(`/movies/${id}/status`,"PUT",v);break;
 case "rating":await api(`/movies/${id}/rating`,"PUT",{stars:Number(v.stars)});break;
 case "review":await api(`/movies/${id}/review`,"PUT",v);break;
 case "collection":{const c=await api("/collections","POST",v);location.hash="collection/"+c.id;break}
 case "item":await api(`/collections/${id}/items/${Number(v.mid)}`,"PUT",{recommendation:v.recommendation});break;
 }say("操作成功");await draw();}catch(e){say(e.message,true)}
});
document.addEventListener("click",async e=>{
 const b=e.target.closest("button[data-op]");if(!b)return;e.preventDefault();const id=Number(b.dataset.id);
 try{switch(b.dataset.op){
 case "logout":{const r=await api("/logout","POST");me=null;csrf=r.csrf;sessionView();location.hash="movies";break}
 case "prev":filter.page=Math.max(1,filter.page-1);break;case "next":filter.page++;break;
 case "removeStatus":await api(`/movies/${id}/status`,"DELETE");break;
 case "removeRating":await api(`/movies/${id}/rating`,"DELETE");break;
 case "removeReview":await api(`/movies/${id}/review`,"DELETE");break;
 case "like":case "unlike":await api(`/reviews/${id}/like`,b.dataset.op==="like"?"PUT":"DELETE");break;
 case "follow":case "unfollow":await api(`/users/${id}/follow`,b.dataset.op==="follow"?"PUT":"DELETE");break;
 case "removeItem":await api(`/collections/${Number(b.dataset.cid)}/items/${id}`,"DELETE");break;
 case "deleteCollection":if(!confirm("确认删除整个片单？"))return;await api(`/collections/${id}`,"DELETE");location.hash="collections";break;
 }say("操作成功");await draw()}catch(e){say(e.message,true)}
});
window.addEventListener("hashchange",draw);
(async()=>{try{const s=await api("/session");me=s.user;csrf=s.csrf;sessionView();await draw()}catch(e){say(e.message,true)}})();
