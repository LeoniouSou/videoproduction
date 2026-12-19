"use strict";

let coverRatio="3x4",coverTarget=null;
function rememberCover(key){
 coverTarget=key;
 try{sessionStorage.setItem("view-cover:"+state.draftId,key||"");}catch{}
}
function coverResult(action,params){
 if(state.prepared){coverTarget=null;return;}
 if(action==="revise-cover")rememberCover(state.coverEdits.at(-1).key);
 else if(action==="choose-cover")rememberCover(params.gate);
 else if(action==="copy-cover")rememberCover(state.coverCards.at(-1).key);
 else if(action==="cover-photo")rememberCover(null);
 else{
   coverTarget=null;
   try{coverTarget=sessionStorage.getItem("view-cover:"+state.draftId);}catch{}
 }
}
function viewCover(key){
 if(busy||recording)return;
 rememberCover(key);warn("");render();
 composer.hidden=!composer.children.length;
 ($(".cover-studio")||$(".cover-heading")).scrollIntoView({block:"start"});
}
function nextProof(item){
 const next=btn("下一步，预览整套分镜",()=>run("preview",{gate:item.key}),"primary next-proof");
 next.append(icon("arrow"));
 return next;
}
function coverStudio(current,all,chosen,sizes,zoom,download){
 const origin=current.origin||current.key;
 const versions=all.filter(c=>(c.origin||c.key)===origin);
 const parent=versions.find(c=>c.key===current.parent);
 const saved=current.key===chosen?.key;
 const label=c=>c.number?"第 "+c.number+" 版":"原版";
 const toggle=group("aspect-choice"),compare=group("compare-covers");
 const title=group("studio-title",btn("‹ 全部封面",()=>viewCover(null),"bare"),tag("h1","修改封面"));
 const top=group("row",title,toggle);
 let before=parent;
 function draw(){
   pick(toggle,coverRatio);
   compare.replaceChildren();
   for(const item of [before,current].filter(Boolean)){
     const image=tag("img");image.src=item.images[coverRatio];image.alt=item.title+" · "+label(item);
     const enlarge=btn("",()=>zoom(versions.indexOf(item),versions),"cover-photo");
     enlarge.append(image);enlarge.setAttribute("aria-label","放大"+image.alt);
     const note=item.key===chosen?.key?"已选用":item===current?"正在看":"对比";
     const cap=group("row",tag("b",label(item)),tag("small",note));
     compare.append(group("compare-frame"+(item===current?" current":""),cap,enlarge));
   }
 }
 sizes(toggle,draw);draw();
 const left=group("cover-proof",compare);
 if(parent&&parent.key!==origin){
   const swap=btn("和原版对比",()=>{
     before=before===parent?versions[0]:parent;
     swap.textContent=before===parent?"和原版对比":"和上一版对比";draw();
   },"bare");
   left.append(swap);
 }
 const rail=group("version-rail");
 versions.forEach(item=>{
   const jump=btn(label(item),()=>viewCover(item.key));
   jump.title=item.note||item.title;jump.setAttribute("aria-pressed",String(item.key===current.key));
   if(item.key===chosen?.key)jump.prepend(icon("check"));
   rail.append(jump);
 });
 const right=group("revise-panel",group("row",tag("h2",current.title),tag("small",label(current))));
 if(versions.length>1)right.append(rail);
 if(current.note){
   right.append(group("cover-dialogue",tag("p","你说　"+current.note),tag("b","已调整　"+current.changes.join(" · "))));
 }
 const text=current.translation||state.pages[0].cn;
 right.append(tag("p",text,"cover-translation"));
 if(saved){
   right.append(group("cover-saved",group("row",group("cover-success",icon("check"),tag("b","已选用 "+label(current))),
     group("cover-downloads",download(current,"3x4"),download(current,"9x16"))),nextProof(current)));
 }else{
   const hint=chosen?"当前仍选用 "+chosen.title+" · "+label(chosen):"采用后可下载两种画幅";
   right.append(group("row adopt-cover",tag("small",hint),btn(current.number?"采用这版":"选用这张",
     ()=>run("choose-cover",{gate:current.key}),"primary")));
 }
 const submit=note=>note?run("revise-cover",{gate:current.key,note}):warn("请写下修改意见，或点下方快捷调整。");
 const {input,editor}=box("coverNote",current.scene?"例如，把学费放在第一行，校门放大一点，其他不动。":"例如，标题居中，第二行重点用橙色。",1200,
   submit,"生成新版","note:cover:"+state.draftId+":"+current.key);
 const quick=group("quick-cover",tag("small","一键调整"));
 for(const [key,name] of [["layout","换个版式"],["zoom","放大照片"],["larger","放大文字"],["accent","换强调色"]]){
   if(key==="zoom"&&(!current.scene||current.tune?.zoom>=180)||key==="larger"&&current.tune?.size>=135)continue;
   quick.append(btn(name,()=>{
     if(input.value.trim()){
       input.value=input.value.trim()+"，"+name;input.dispatchEvent(new Event("input"));input.focus();return;
     }
     run("revise-cover",{gate:current.key,quick:key});
   }));
 }
 right.append(tag("b","基于"+label(current)+"，还想怎么改？"),editor,quick,
   tag("small","点「生成新版」会将当前两种画幅和修改意见发送给 DeepSeek。快捷调整在本机完成。","studio-tip"),
   tag("small",state.locked?.includes(1)?"封面文字已锁定，仍可调整画面和排版。":"新版先对比，采用后更新封面和清单，保留原审稿及正文。","studio-tip"));
 panel.append(group("cover-studio",top,group("studio-body",left,right)));
 composer.append(group("row cover-bottom",btn("返回改稿",()=>run("back"),"sub"),btn("回到全部封面",()=>viewCover(null),"sub")));
}

function cover(){
 const all=state.coverCards.concat(state.prepared?[]:state.coverEdits||[]);
 const chosen=all.find(c=>c.key===(state.prepared?state.gate:state.chosenCover));
 const cards=state.coverCards.map(c=>chosen?.origin===c.key?chosen:c);
 const current=!state.prepared&&all.find(c=>c.key===coverTarget);
 let ratio=coverRatio,selected=chosen?.key;
 const list=group("cover-grid"),switcher=group("aspect-choice"),feedback=group("cover-saved");
 const allow=tag("input");allow.type="checkbox";allow.id="allow";
 const caption=tag("small",state.prepared?"模板可直接生成分镜。改封面会另存自由稿，不改变原视频模板。":cards.some(c=>c.scene)?"点图放大，也可以直接改这张。选用后仍能用语音或文字继续修改。":"先对比文字排版，或添加校门、校园实景。选用后仍可修改。");
 const badge=n=>String(n+1).padStart(2,"0");
 function download(item,r){
   const a=link("下载 "+r.replace("x",":")+" 封面",item.images[r]);
   a.download="MrSu-"+item.key+"-"+r+".png";
   return a;
 }
 function select(item){
   if(!state.prepared){
     if(item.key!==selected)run("choose-cover",{gate:item.key});
     else viewCover(item.key);
     return;
   }
   selected=item.key;allow.checked=false;refresh();
   allow.focus();
 }
 function sizes(target,redraw){
   for(const r of ["3x4","9x16"]){
     const b=btn(r.replace("x",":"),()=>{coverRatio=ratio=r;redraw();});
     b.dataset.key=r;target.append(b);
   }
   pick(target,ratio);
 }
 function modify(item){
   if(state.prepared)run("copy-cover",{gate:item.key});
   else viewCover(item.key);
 }
 function zoom(index,items=cards){
   const dialog=tag("dialog","","cover-zoom"),image=tag("img"),title=tag("b");
   const toggle=group("aspect-choice"),action=btn("",()=>{dialog.close();select(items[index]);},"primary");
   const edit=btn(state.prepared?"另存自由稿修改":"改这张",()=>{dialog.close();modify(items[index]);},"sub");
   const close=btn("关闭",()=>dialog.close(),"sub"),stage=group("large-cover",image);
   function show(){
     const item=items[index];image.src=item.images[ratio];image.alt=item.title;
     title.textContent=(current?"第 "+(item.number||1)+" 版":badge(index))+"  "+item.title;
     action.textContent=item.key===selected?"已选用":"选用这张";
     pick(toggle,ratio);
   }
   const step=delta=>{index=(index+delta+items.length)%items.length;show();};
   sizes(toggle,show);
   const arrows=group("zoom-nav",btn("上一张",()=>step(-1)),btn("下一张",()=>step(1)));
   arrows.hidden=items.length<2;
   dialog.append(group("row",title,close),stage,group("row",arrows,toggle,group("zoom-nav",edit,action)));
   dialog.onkeydown=e=>{if(e.key==="ArrowLeft")step(-1);if(e.key==="ArrowRight")step(1);};
   dialog.onclose=()=>{
     dialog.remove();
     if(busy)return;
     if(!current&&list.isConnected)refresh();
     else if(current&&coverTarget===current.key)render();
   };
   dialog.setAttribute("aria-label","封面大图");document.body.append(dialog);show();dialog.showModal();
 }
 function refresh(){
   pick(switcher,ratio);
   list.replaceChildren();
   cards.forEach((item,i)=>{
     const active=item.key===selected;
     const photo=btn("",()=>zoom(i),"cover-photo");
     photo.setAttribute("aria-label","放大 "+item.title);
     const img=tag("img");img.alt=item.scene||item.title;img.src=item.images[ratio];photo.append(img);
     const choose=btn(active?"已选用":"选用这张",()=>select(item),"pick-cover");
     choose.setAttribute("aria-pressed",String(active));choose.setAttribute("aria-label","选用 "+item.title);
     if(active)choose.prepend(icon("check"));
     const name=group("cover-name",tag("span",badge(i),"cover-index"),tag("b",item.title));
     if(item.number)name.append(tag("small","第 "+item.number+" 版","suggested"));
     else if(item.skin==="full"&&item.source)name.append(tag("small","推荐","suggested"));
     const opts=group("row",tool(state.prepared?"另存自由稿修改":"改这张","edit",()=>modify(item),"bare"),choose);
     const row=group("cover-meta",name,tag("p",item.reason),opts);
     const edits=all.filter(c=>c.origin===(item.origin||item.key));
     if(edits.length)row.append(btn("查看 "+edits.length+" 个修改版",()=>viewCover(edits.at(-1).key),"history-cover"));
     const card=group("cover-card"+(active?" using":""),photo,row);
     if(item.sign)row.querySelector("p").append(tag("span",item.source?" · 可见校名":" · 注意校名"));
     list.append(card);
   });
 }
 if(current)return coverStudio(current,all,chosen,sizes,zoom,download);
 sizes(switcher,refresh);
 panel.append(group("row cover-heading",group("cover-heading-text",tag("h1","选择封面"),caption),switcher));
 if(chosen&&!state.prepared){
   feedback.append(group("row",group("cover-success",icon("check"),tag("b","已保存 · "+chosen.title+(chosen.number?" · 第 "+chosen.number+" 版":""))),
      group("cover-downloads",tool("继续修改","edit",()=>viewCover(chosen.key),"sub"),download(chosen,"3x4"),download(chosen,"9x16")),nextProof(chosen)),
      tag("small","已选封面会作为视频第一帧。预览后仍可返回修改，确认后才生成视频。"));
   panel.append(feedback);
 }
 panel.append(list);refresh();
 if(state.prepared){
   if(state.skippedCovers?.length)panel.append(detail("有 "+state.skippedCovers.length+" 张照片未通过检查",state.skippedCovers.join("\n")));
   const label=tag("label","","check");label.append(allow,"允许选中的实景在视频和海报中露出校名");
   panel.append(label);
   footer("生成双画幅分镜",()=>!selected?warn("请选一张封面。"):allow.checked?run("preview",{gate:selected,allowSign:true}):warn("请确认校名展示范围。"));
 }else{
   const scene=tag("select");scene.setAttribute("aria-label","照片场景");
   for(const [key,text] of [["gate","校门"],["campus","校园"],["landmark","校园地标"],["aerial","校园航拍"]]){
      const option=tag("option",text);option.value=key;scene.append(option);
   }
   const file=tag("input");file.type="file";file.accept="image/jpeg,image/png,image/webp";file.hidden=true;
   file.onchange=()=>{
      const picture=file.files[0];file.value="";
      if(!picture)return;
      if(!["image/jpeg","image/png","image/webp"].includes(picture.type)||picture.size>15*1024*1024)
        return warn("仅支持 15 MB 以内的 JPG、PNG 或 WebP 照片。");
      run("cover-photo",{file:picture,scene:scene.value});
   };
   const add=group("row add-cover",tag("small","有更好的本校实景？选场景后加图，沿用已审标题。"),
      group("cover-downloads",scene,tool("添加照片","plus",()=>file.click(),"sub"),file));
   panel.append(add);
   const more=tag("details","","cover-more");
   more.append(tag("summary","素材来源与内部清单"));
   state.coverCards.forEach((c,i)=>{
     if(!c.source)return;
     const source=link(badge(i)+"  "+c.title,c.source);source.target="_blank";source.rel="noopener";more.append(source);
   });
   more.append(link("下载文案和选图清单",state.guide));
   const bottom=group("row cover-bottom",btn("返回改稿",()=>run("back"),"sub"),more);
   if(chosen)bottom.append(nextProof(chosen));
   composer.append(bottom);
 }
}
