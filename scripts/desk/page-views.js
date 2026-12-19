"use strict";
let pageLoad=null,viewData=null,viewRatio="3x4";

function viewRatios(){
 const el=group("aspect-choice");
 for(const r of ["3x4","9x16"]){
   const button=btn(r.replace("x",":"),()=>{
     viewRatio=r;pick(el,r);refreshFrames();
   });
   button.dataset.key=r;el.append(button);
 }
 pick(el,viewRatio);return el;
}
function addPreview(card,n){
 const body=group("review-words");
 while(card.children.length>1)body.append(card.children[1]);
 const stage=group("review-frame",tag("small","排版中…"));
 stage.dataset.page=String(n);
 card.append(group("review-pair",stage,body));
}
async function loadViews(){
 const revision=state.revision;
 viewData=null;
 try{
   const reply=await fetch("/action",{method:"POST",headers:{"Content-Type":"application/json","X-Desk":token},
     body:JSON.stringify({action:"page-views",revision})});
   const result=await reply.json();
   if(!reply.ok||result.error)throw new Error(result.error||"读取预览失败");
   if(revision!==state.revision||state.step!==2)return;
   viewData=result;refreshFrames();
 }catch(e){
   if(state.revision!==revision)return;
   document.querySelectorAll(".review-frame").forEach(stage=>stage.replaceChildren(tag("small","预览未完成")));
   const retry=btn("重试预览",()=>{retry.parentElement.remove();pageLoad=loadViews();},"sub");
   $(".view-help")?.after(group("row preview-problem",tag("small",e.message),retry));
 }
}
function refreshFrames(){
 if(!viewData)return;
 const duration=$(".document-meta span:nth-of-type(2)");
 if(duration&&viewData.views.every(v=>v.seconds)){
   duration.textContent="预计 "+(viewData.views.reduce((sum,v)=>sum+v.seconds,0)).toFixed(1)+" 秒";
 }
 document.querySelectorAll(".review-frame").forEach(stage=>{
   const n=Number(stage.dataset.page),item=viewData.views[n-1];
   if(!item)return;
   const sheet=stage.closest(".sheet");
   if(item.seconds)sheet.querySelector(".duration").textContent=item.seconds+" 秒";
   if(item.error){stage.replaceChildren(tag("small",item.error));return;}
   const img=tag("img");img.alt=pageName(n)+" · "+state.pages[n-1].label;img.src=item.images[viewRatio];
   const view=btn("",()=>openVisual(n),"thumb-view");view.append(img);view.setAttribute("aria-label","放大"+pageName(n));
   const label=n===1&&!state.prepared?(viewData.chosen?"已选封面":"候选封面"):
      item.kind==="signoff"?"固定片尾":state.prepared?"模板预览":"调画面";
   const action=btn(label,()=>openVisual(n),"thumb-action");
   if(label==="调画面")action.prepend(icon("edit"));
   stage.replaceChildren(view,action);
   if(item.rematched)stage.append(tag("small","原图已占用或不可用，已自动重排"));
 });
 const image=$("#visualPhoto");
 if(image)image.src=viewData.views[Number(image.dataset.page)-1].images[viewRatio];
}
function visualBusy(working){
 const dialog=$(".visual-modal[open]");
 if(!dialog)return;
 const status=dialog.querySelector(".visual-status");
 status.hidden=!working;
 if(working)dialog.querySelector(".form-error").hidden=true;
 dialog.querySelectorAll("select").forEach(s=>s.disabled=working);
}
function openVisual(n){
 const item=viewData.views[n-1];
 const modal=tag("dialog","","visual-modal");
 const title=tag("h2",pageName(n)+" · "+state.pages[n-1].label);
 const close=btn("完成",()=>modal.close(),"sub");
 modal.setAttribute("aria-label","查看及调整画面");
 modal.oncancel=e=>{if(recording||busy)e.preventDefault();};
 modal.onclose=()=>modal.remove();
 const image=tag("img");image.id="visualPhoto";image.alt=title.textContent;image.dataset.page=n;image.src=item.images[viewRatio];
 const full=link("查看原图",image.src);full.target="_blank";full.rel="noopener";
 full.onclick=()=>{full.href=image.src;};
 const left=group("visual-left",image,full);
 const form=group("visual-options");
 const error=tag("div","","form-error");error.hidden=true;
 const status=tag("small","正在重新排版和核对两种画幅…","visual-status");status.hidden=true;
 modal.append(group("row visual-head",title,viewRatios(),close),group("visual-layout",left,form));
 const message=text=>{error.textContent=text;error.hidden=false;error.scrollIntoView({block:"nearest"});};
 const look=item.look||{},patch={};
 function option(key,name,entries,value){
   const select=tag("select");select.setAttribute("aria-label",name);
   for(const [k,t] of entries){
     const opt=tag("option",t);opt.value=String(k);select.append(opt);
   }
   select.value=String(value);
   select.onchange=()=>{
     const v=select.value;
     if(v===String(value))delete patch[key];
     else patch[key]=["size","zoom"].includes(key)?Number(v):v;
   };
   const label=tag("label",name);label.append(select);return label;
 }
 const fields=group("visual-fields");
 if(state.prepared||n===1||item.kind==="signoff"){
   form.append(tag("p",state.pages[n-1].en,"en"),tag("p",state.pages[n-1].cn,"cn"));
   if(state.prepared){
      form.append(tag("small","模板按原版式显示每页的第一个镜头。另存自由稿后可独立调整画面。"),
        btn("另存为自由稿",()=>{modal.close();editDialog("free-copy");},"sub"));
   }else if(n===1){
      form.append(tag("small",viewData.coverTitle+" · "+(viewData.chosen?"已选封面":"临时预览，尚未选用")),
        btn("选图或修改封面",()=>{modal.close();run("prepare-cover");},"primary"));
   }else form.append(tag("small","使用固定的 Mr.Su 真人品牌片尾。"));
 }else{
   const body=item.kind==="body";
   form.append(tag("small","手动排版在本机完成。点「AI 调画面」会将本页两种画幅和意见发送给 DeepSeek。"));
   if(body){
     const choices=[["auto","自动配图"],["none","纯文字排版"]];
     for(const photo of viewData.photos){
       const taken=viewData.views.findIndex(v=>v.photo===photo.key);
       choices.push([photo.key,taken>=0&&taken!==n-1?"与第 "+(taken+1)+" 页互换":photo.title]);
     }
     const source=option("photo","本校实景",choices,look.photo||"auto");
     const file=tag("input");file.type="file";file.accept="image/jpeg,image/png,image/webp";file.hidden=true;
     const scene=option("scene","新照片场景",[["campus","校园"],["gate","校门"],["landmark","地标"],["aerial","航拍"]],"campus");
     scene.querySelector("select").onchange=null;
     file.onchange=()=>{
       const picture=file.files[0];file.value="";
       if(!picture)return;
       if(picture.size>15*1024*1024)return message("请选 15 MB 以内的本校照片。");
       run("cover-photo",{file:picture,scene:scene.querySelector("select").value,page:n});
     };
     const current=viewData.photos.find(p=>p.key===item.photo);
     form.append(group("row",tag("b","照片与构图"),tag("small",current?.title||"当前为文字版")));
     const sceneBox=group("visual-fields scene-fields",source,scene,btn("添加照片",()=>file.click(),"sub"),file);
     form.append(sceneBox);
     const peek=group("visual-choices");
     for(const photo of viewData.photos){
       const taken=viewData.views.findIndex(v=>v.photo===photo.key);
       const label=taken>=0&&taken!==n-1?"与第 "+(taken+1)+" 页互换":photo.title;
       const pickPhoto=btn("",()=>{
         const select=source.querySelector("select");select.value=photo.key;select.onchange();
         pick(peek,photo.key);
       });
       pickPhoto.dataset.key=photo.key;
       const preview=tag("img");preview.src=photo.url;preview.alt=photo.title;
       pickPhoto.append(preview,tag("span",label));peek.append(pickPhoto);
     }
     const select=source.querySelector("select"),update=select.onchange;
     select.onchange=()=>{update();pick(peek,select.value);};
     pick(peek,item.photo);form.append(peek);
     fields.append(option("layout","照片位置",[["auto","自动"],["top","图上文下"],["bottom","文上图下"]],look.layout||"auto"),
       option("height","照片占比",[["small","小"],["normal","标准"],["big","大"]],look.height||"normal"));
   }
   const sizes=[...new Set([80,90,100,110,120,125,look.size||100])].sort((a,b)=>a-b);
   fields.append(option("tone","底色",[["auto","自动"],["paper","白色"],["sky","浅蓝"],["mint","薄荷"],["cream","暖白"]],look.tone||"auto"),
     option("accent","强调色",[["blue","品牌蓝"],["orange","橙色"],["green","墨绿"]],look.accent||"blue"),
     option("align","对齐",[["auto","自动"],["left","靠左"],["center","居中"]],look.align||"auto"),
     option("size","字号",sizes.map(s=>[s,s+"%"]),look.size||100));
   if(state.pages[n-1].en.includes("\n"))fields.append(
      option("focus","重点",[["first","第一行"],["second","后面的内容"],["equal","均衡"]],look.focus||"first"));
   const apply=btn("应用调整",()=>{
     if(!Object.keys(patch).length)return message("请先调整一个选项。");
     const other=patch.photo?viewData.views.findIndex(v=>v.photo===patch.photo):-1;
     run("page-look",{page:n,patch,swap:other>=0&&other!==n-1?other+1:null});
   },"primary");
   form.append(fields,group("row",btn("恢复自动排版",()=>run("page-look",{page:n,reset:true,patch:{}}),"bare"),apply));
   const {editor}=box("visualNote","例如，保留文字，把价格放大，照片放上面。",1000,
     note=>!note?message("请先说说你希望怎么改。"):Object.keys(patch).length?message("请先应用上方的手动调整，再让 AI 看新版。"):run("page-look",{page:n,note}),
     "AI 调画面","visual:"+state.chat+":"+state.code+":"+n);
   form.append(tag("b","让 AI 看图调整"),editor);
 }
 form.append(status,error);
 document.body.append(modal);modal.showModal();
}
