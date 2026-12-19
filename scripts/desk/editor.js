"use strict";

// The server owns the document and validates one action at a time.
const pageName=n=>n===0?"发布开头":"第 "+n+" 页";
const pageNo=n=>String(n).padStart(2,"0");
const isLocked=n=>state.locked.includes(n);
const pageField=n=>state.editFields.find(p=>p.page===n);
const wordCount=text=>text.split(/\s+/).filter(w=>/[a-z0-9]/i.test(w)).length;
const pageTime=p=>Math.max(2,Math.ceil(0.6+wordCount(p.en)/3.4));
const lastBody=()=>state.recommendationPage?state.recommendationPage-1:state.pages.length-2;
const localAction=(operation,page,extra={})=>run("manual",{operation,page,...extra});

function tool(text,symbol,fn,cls="tool",title=text){
 const button=btn(text,fn,cls);
 button.prepend(icon(symbol));button.title=title;button.setAttribute("aria-label",title);
 return button;
}
function toast(message){
 $(".saved-toast")?.remove();
 const el=group("saved-toast",icon("check"),tag("span",message+" · 已保存"));
 el.setAttribute("role","status");document.body.append(el);
 setTimeout(()=>el.remove(),2500);
}
function jumpTo(id){
 document.getElementById(id)?.scrollIntoView({block:"center",behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"instant":"smooth"});
}
function pageIndex(){
 const list=group("paper page-index",group("row",group("aside-title",icon("note"),tag("h3","页面目录")),tag("small",state.pages.length+" 页")));
 state.pages.forEach((p,i)=>{
   const n=i+1;
   const go=btn("",()=>jumpTo("page-"+n),"jump");
   go.append(tag("small",pageNo(n)),tag("span",p.label));
   if(isLocked(n))go.append(icon("locked"));
   list.append(go);
 });
 list.append(tool("整稿 AI 改写","star",()=>{$("#feedback").dispatchEvent(new Event("whole"));$("#feedback").focus();jumpTo("feedback");},"index-ai"));
 return list;
}
function reviewToolbar(){
 const undo=tool("撤销","undo",()=>run("undo"));
 const redo=tool("重做","redo",()=>run("redo"));
 undo.disabled=!state.canUndo;redo.disabled=!state.canRedo;
 const bar=group("row review-toolbar",group("history-tools",undo,redo));
 if(state.prepared){
   bar.append(tool("另存为自由稿","edit",()=>editDialog("free-copy"),"sub"));
 }else{
   bar.append(tool("添加正文","plus",()=>editDialog("insert",lastBody()),"add-last"));
 }
 return bar;
}
let draggingPage=null;
function endDrag(){
 draggingPage=null;
 document.querySelectorAll(".moving,.drop-up,.drop-down").forEach(el=>el.classList.remove("moving","drop-up","drop-down"));
}
function reorder(section,n,handle){
 if(handle){
   handle.draggable=true;
   handle.ondragstart=e=>{
     if(recording||busy){e.preventDefault();return;}
     draggingPage=n;
     e.dataTransfer.effectAllowed="move";
     e.dataTransfer.setData("text/plain",String(n));
     section.classList.add("moving");
   };
   handle.ondragend=endDrag;
 }
 section.ondragover=e=>{
   if(!draggingPage||n===draggingPage)return;
   e.preventDefault();e.dataTransfer.dropEffect="move";
   section.classList.add(n>draggingPage?"drop-down":"drop-up");
 };
 section.ondragleave=e=>{if(!section.contains(e.relatedTarget))section.classList.remove("drop-down","drop-up");};
 section.ondrop=e=>{
   if(!draggingPage)return;
   e.preventDefault();
   const from=draggingPage;
   endDrag();
   if(from!==n)localAction("move",from,{to:n});
 };
}
function pageCard(page,n,choose){
 const flexible=!state.prepared&&n>=2&&n<=lastBody();
 const pick=n===state.recommendationPage;
 const field=pageField(n),frozen=isLocked(n),change=state.revisionInfo?.changes.find(row=>row.page===n&&row.after);
 const heading=group("page-head");
 const card=group("copy sheet"+(frozen?" frozen":"")+(change?" changed":""),heading);
 card.id="page-"+n;
 if(flexible){
   let grip;
   if(!frozen){
     grip=tag("span","","drag-grip");grip.append(icon("grip"));grip.title="拖动调整正文顺序";
     heading.append(grip);
   }
   reorder(card,n,grip);
 }
 heading.append(tag("span",n?pageNo(n):"文","folio"),tag("b",page.label,"page-label"));
 if(change)heading.append(tag("small",change.before?"已修改":"新增","changed-flag"));
 if(n!==0){
   const words=wordCount(page.en);
   const hint=field&&!state.prepared?words+" 词 · ":"";
   heading.append(tag("small",hint+"约 "+pageTime(page)+" 秒","duration"));
 }
 if(field){
   const lock=tool(frozen?"已锁定":"锁定",frozen?"locked":"unlocked",()=>localAction("lock",n),"tool freeze",
                   (frozen?"解锁":"锁定")+pageName(n));
   lock.setAttribute("aria-pressed",String(frozen));heading.append(lock);
 }else heading.append(tag("small","固定","fixed"));
 if(pick)card.append(tag("strong","Mr.Su’s Pick","pick-title"));
 card.append(tag("p",page.en,"en"),tag("p",page.cn,"cn"));
 if(change?.meaning){
   card.append(group("editor-meaning",tag("b","这页想说什么 · 仅供审稿"),tag("p",change.meaning)));
 }
 if(field&&!state.prepared&&wordCount(page.en)>state.wordLimit)
   card.append(tag("small","建议压到 "+state.wordLimit+" 词以内，保留数字、单位和关键条件。","length-hint"));
 if(change?.before){
   const old=detail("修改前",change.before.en+"\n"+change.before.cn);
   card.append(old);
 }
 if(field&&!frozen){
   const tools=group("page-tools");
   const ai=tool("AI 改稿","star",()=>choose(n),"tool edit-page","AI 改稿 · "+pageName(n));
   ai.dataset.number=n;
   tools.append(tool("编辑","edit",()=>editDialog("edit",n),"tool pen","编辑"+pageName(n)),ai);
   if(flexible){
     tools.append(tool("拆分","split",()=>editDialog("split",n),"tool","拆分"+pageName(n)));
     const last=lastBody();
     if(n<last&&!isLocked(n+1))tools.append(tool("合并下一页","merge",()=>editDialog("merge",n)));
     const positions=group("page-moves");
     if(n>2)positions.append(tool("","up",()=>localAction("move",n,{to:n-1}),"tool","上移"+pageName(n)));
     if(n<last)positions.append(tool("","down",()=>localAction("move",n,{to:n+1}),"tool","下移"+pageName(n)));
     if(last>2)positions.append(tool("","trash",()=>localAction("remove",n),"tool remove-page","删除"+pageName(n)));
     tools.append(positions);
   }
   card.append(tools);
 }
 if(n>0)addPreview(card,n);
 panel.append(card);
 if(!state.prepared&&(flexible||n===1)){
   panel.append(group("insert-row",tool("在此加页","plus",()=>editDialog("insert",n),"insert","在第 "+n+" 页后插入正文")));
 }
}
function copy(){
 const topic=state.topics.find(t=>t.id===state.code);
 const info=state.revisionInfo;
 let selected=null;
 const seconds=state.pages.reduce((sum,p)=>sum+pageTime(p),0);
 panel.append(group("row",tag("h1","逐页审图文"),link("下载审核稿",state.download)),
   tag("p",topic.title,"focusline"),
   group("document-meta",tag("b",state.prepared?"模板稿":"自由稿"),tag("span",state.pages.length+" 页"),
         tag("span","预计阅读 "+seconds+" 秒"),tag("span","已保存到本机")));
 const toolbar=reviewToolbar();
 toolbar.append(viewRatios());
 panel.append(toolbar);
 if(!state.prepared&&!state.recommendationPage){
   panel.append(group("row",tag("small","这份旧稿缺少独立推荐页。请按 BD 原话写明适合谁、为什么。"),
     tool("补 Mr.Su 推荐","plus",()=>editDialog("pick",lastBody()),"sub")));
 }
 if(info&&!info.local){
   const summary=detail("上次 AI 改稿 · "+info.changes.length+" 处变化","你的意见　"+info.note);
   summary.className="summary-note";
   for(const c of info.changes.filter(c=>!c.after))summary.append(detail("查看已移除的原"+pageName(c.page),c.before.en+"\n"+c.before.cn));
   panel.append(summary);
 }
 panel.append(tag("small",state.prepared?"模板展示各页首个镜头。改版式或换图可另存为自由稿。":"改完文案自动更新本页。点图放大，点「调画面」换照片、构图或配色。","view-help"));
 const scope=group("row edit-scope");
 const {editor,input}=box("feedback","例如，把学费和住宿合在一页，升学去向提前讲…",1200,
   note=>note?run("draft",{code:state.code,note,page:selected}):warn("先说说你想修改哪一处。"),"AI 改稿");
 const scopeKey=input.dataset.noteKey+":page";
 function choose(number,restore=false){
   selected=number;
   try{
     if(number===null)sessionStorage.removeItem(scopeKey);
     else sessionStorage.setItem(scopeKey,String(number));
   }catch{}
   scope.replaceChildren(tag("b",number===null?"整稿 AI 改写":"只改"+pageName(number)));
   input.placeholder=number===null?"例如，把学费和住宿合在一页，升学去向提前讲…":"直接说哪里看不懂，AI 会重写这页，并在审稿区解释原意。";
   if(number!==null)scope.append(btn("取消指定",()=>choose(null),"bare"));
   else scope.append(tag("small","锁定页会保留原文"));
   for(const el of panel.querySelectorAll(".edit-page")){
     el.setAttribute("aria-pressed",String(number!==null&&el.dataset.number===String(number)));
   }
   if(number!==null&&!restore){input.focus({preventScroll:true});jumpTo("feedback");}
 }
 state.pages.forEach((p,i)=>pageCard(p,i+1,choose));
 if(pageField(0))pageCard(pageField(0),0,choose);
 if(state.captions)panel.append(detail("英文发布文案",state.captions.short+"\n\n"+state.captions.full));
 if(state.conversation?.length){
    const last=state.conversation.at(-1);
    panel.append(detail("回看选题依据",[last.summary.audience,last.summary.reason,topic.why].filter(Boolean).join("\n")));
 }
 input.addEventListener("whole",()=>choose(null));
 let last=null;
 try{
   const page=sessionStorage.getItem(scopeKey);
   if(input.value.trim()&&page!==null&&pageField(Number(page))&&!isLocked(Number(page)))last=Number(page);
 }catch{}
 choose(last,true);
 composer.append(scope,editor);
 const chosen=!state.prepared&&state.chosenCover;
 const next=()=>input.value.trim()?warn("还有未发送的修改意见，请先改稿或清空输入框。"):
   chosen?run("preview",{gate:chosen}):run(state.prepared?"confirm":"prepare-cover");
 footer(chosen?"下一步，预览整套分镜":"下一步，选封面",next,btn("重选卖点",()=>run("back"),"sub"));
 pageLoad=loadViews();
}

function splitText(text){
 const marks=[...text.matchAll(/[。！？!?；;·]|[.](?=\s|$)/g)]
    .map(m=>m.index+1).filter(n=>text.slice(n).trim().length);
 if(!marks.length)return [text,""];
 const cut=marks.sort((a,b)=>Math.abs(text.length/2-a)-Math.abs(text.length/2-b))[0];
 return [text.slice(0,cut).trim(),text.slice(cut).trim()];
}
function editDialog(operation,n,correction=null){
 const dialog=tag("dialog","","page-dialog");
 const form=tag("form");
 dialog.append(form);document.body.append(dialog);
 dialog.onclose=()=>dialog.remove();
 const titles={"free-copy":"另存为自由稿",insert:"新增正文",edit:"编辑"+pageName(n),merge:"合并第 "+n+"、"+(n+1)+" 页",split:"拆分"+pageName(n)};
 const title=tag("h2",operation==="pick"?"补 Mr.Su 推荐":titles[operation]);title.id="dialog-title";
 dialog.setAttribute("aria-labelledby","dialog-title");
 const head=group("row dialog-title",title,tool("","close",()=>dialog.close(),"tool","关闭编辑"));
 const area=group("dialog-body");
 const submit=tag("button",operation==="free-copy"?"另存副本":"保存修改","primary");
 const warning=tag("div","","form-error");warning.hidden=true;warning.setAttribute("role","alert");
 form.append(head,area,warning,group("row dialog-footer",tag("small","本机保存 · 不调用 AI"),group("row",btn("取消",()=>dialog.close(),"sub"),submit)));
 const field=pageField(n);
 const editors=[];
 function addEditor(data,heading=""){
   const section=group("form-page");
   if(heading)section.append(tag("b",heading));
   const fields={};
   for(const [key,caption] of [["label","页名"],["en","英文文案"],["cn","中文对照"]]){
     const label=tag("label",caption);
     const el=tag(key==="label"?"input":"textarea");
     const restricted=operation==="edit"&&(state.prepared||n===1||n===state.recommendationPage);
     el.name=key;el.required=true;el.value=data[key]||"";
     el.placeholder=key==="label"?"例如，学费与住宿":key==="en"?"输入给学生看的英文":"输入对应中文";
     el.setAttribute("aria-label",heading+caption);
     if(key==="label"&&(restricted||operation==="pick"))el.readOnly=true;
     el.maxLength=key==="label"?60:key==="en"?(restricted?field.limit:1800):1200;
     if(key!=="label")el.rows=3;
     fields[key]=el;
     label.append(el);section.append(label);
   }
   const hint=tag("small");
   function count(){
     const text=fields.en.value.trim();
     const words=wordCount(text);
     hint.textContent=words+" 词 · "+text.length+" 个英文字符"+(text?" · 预计阅读 "+pageTime({en:text})+" 秒":"")+
       (words>state.wordLimit?" · 建议精简至 "+state.wordLimit+" 词以内":"");
   }
   fields.en.addEventListener("input",count);count();
   section.append(hint);area.append(section);
   editors.push(()=>Object.fromEntries(Object.entries(fields).map(([k,e])=>[k,e.value.trim()])));
 }
 if(operation==="free-copy"){
   area.append(tag("p","原模板和待审稿都会保留。副本可以自由调整页数和顺序，修改结构后需重新安排素材及版式才能出片。"));
 }else{
   if(operation==="pick"){
     addEditor({label:"Mr.Su 推荐"},"推荐会保留在私信前。用两行说清谁最适合，为什么值得选。");
   }else if(operation==="split"){
     area.append(tag("p","已尽量按句子分开。请核对两页的中英文，必要时把句子移到另一页。"));
     const en=splitText(field.en),cn=splitText(field.cn);
     addEditor({label:field.label,en:en[0],cn:cn[0]},"上半页");
     addEditor({label:field.label+"（续）",en:en[1],cn:cn[1]},"下半页");
   }else if(operation==="merge"){
     const next=pageField(n+1);
     const same=next.label.replace(/（续）$/,"")===field.label;
     addEditor({label:same?field.label:field.label+"与"+next.label,en:field.en+" "+next.en,cn:field.cn+" "+next.cn});
   }else{
     if(correction){
       area.append(tag("b","修正 AI 建议后再保存"),tag("p",correction.reason,"form-error"),
         detail("查看原文",field.en+"\n"+field.cn));
     }
     addEditor(operation==="insert"?{}:correction?.row||field);
   }
   area.append(tag("small",state.prepared?"此处只编辑模板中的可变文案，请保留原有费用和条件。":"中英文金额和周期须一致。手动保存的新数字会作为本稿的 BD 补充资料。"));
 }
 form.onsubmit=e=>{
   e.preventDefault();
   warning.hidden=true;
   if(operation==="free-copy")run("free-copy");
   else localAction(operation==="pick"?"insert":operation,n,operation==="split"?{rows:editors.map(read=>read())}:{row:editors[0](),correcting:!!correction});
 };
 dialog.showModal();
 area.querySelector("input:not([readonly]),textarea")?.focus({preventScroll:true});
}
document.addEventListener("keydown",e=>{
 if(!state||state.step!==2||busy||recording||$("dialog[open]")||e.target.matches("input,textarea,[contenteditable]"))return;
 if(!(e.ctrlKey||e.metaKey)||e.altKey)return;
 const k=e.key.toLowerCase();
 if(k!=="z"&&k!=="y")return;
 e.preventDefault();
 if(k==="y"||e.shiftKey){if(state.canRedo)run("redo");}
 else if(state.canUndo)run("undo");
});
