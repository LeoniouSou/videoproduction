"use strict";
const $ = q=>document.querySelector(q);
const panel=$("#panel"), error=$("#error"), live=$("#live"), composer=$("#composer"), brief=$("#brief");
let state, token, busy=false, recentRequest;
const paths={
 mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0z M5 11v1a7 7 0 0 0 14 0v-1M12 19v3M9 22h6',
 stop:'M6 6h12v12H6z',
 send:'M12 20V4m-7 7 7-7 7 7',
 check:'M5 12l4 4 10-10',
 note:'M6 3h9l4 4v14H5V3h1M9 11h6m-6 4h5M14 3v5h5',
 clock:'M12 7v5l4 2m5-2a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
 star:'M12 2c1 6 4 9 10 10-6 1-9 4-10 10-1-6-4-9-10-10 6-1 9-4 10-10z',
 arrow:'M4 12h16m-6-6 6 6-6 6',
 edit:'m15 5 4 4M4 20l4-1L21 6l-4-4L4 15z',
 undo:'M9 5 3 11l6 6M3 11h11a6 6 0 0 1 6 6v2',
 redo:'m15 5 6 6-6 6m6-6H10a6 6 0 0 0-6 6v2',
 split:'M4 4h16v5H4zM4 15h16v5H4z',
 merge:'M4 8l5 4-5 4m16-8-5 4 5 4M12 4v16',
 trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
 locked:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 4v3',
 unlocked:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0m-4 7v3',
 plus:'M12 5v14M5 12h14',
 up:'M12 20V4m-6 6 6-6 6 6',
 down:'M12 4v16m-6-6 6 6 6-6',
 grip:'M9 5v.1M15 5v.1M9 12v.1M15 12v.1M9 19v.1M15 19v.1',
 close:'m6 6 12 12M6 18 18 6'
};
function icon(name){
 const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg"),p=document.createElementNS(ns,"path");
 svg.setAttribute("viewBox","0 0 24 24");svg.setAttribute("aria-hidden","true");p.setAttribute("d",paths[name]);svg.append(p);return svg;
}
function tag(type,text,cls){const el=document.createElement(type);if(cls)el.className=cls;if(text)el.textContent=text;return el;}
function group(cls,...kids){const el=tag("div","",cls);el.append(...kids);return el;}
function btn(label,click,cls){const el=tag("button",label,cls);el.type="button";el.onclick=click;return el;}
function link(label,url){const a=tag("a",label);a.href=url;return a;}
function detail(title,content){
 const d=tag("details");d.append(tag("summary",title),typeof content==="string"?tag("p",content):content);return d;
}
function progress(text,phase){
 if(live.hidden)live.replaceChildren(avatar(),group("response",tag("p"),tag("small","","phase")));
 live.hidden=false;
 live.querySelector("p").textContent=text || "正在整理这轮信息…";
 live.querySelector(".phase").textContent=phase==="topics"?"正在比较可用的选题…":"";
 if(phase==="reply"||phase==="topics")live.scrollIntoView({block:"nearest"});
}
function warn(s){error.hidden=!s;error.textContent=s;if(s)error.scrollIntoView({block:"nearest"});}
async function streaming(response){
 const reader=response.body.getReader(),decoder=new TextDecoder();
 let buffer="",result;
 while(true){
   const {done,value}=await reader.read();
   buffer+=decoder.decode(value,{stream:!done});
   const lines=buffer.split("\n");buffer=lines.pop();
   for(const line of lines){
     if(!line)continue;
     const event=JSON.parse(line);
     if(event.error)throw new Error(event.error);
     if(event.state)result=event.state;else progress(event.text,event.phase);
   }
   if(done)break;
 }
 if(!result)throw new Error("连接中断，本轮输入已保留。");
 return result;
}
function lock(value){
 document.querySelectorAll("button,input,textarea").forEach(el=>{
   if(value&&!el.disabled){el.disabled=true;el.dataset.requestLock="1";}
   else if(!value&&el.dataset.requestLock){el.disabled=false;delete el.dataset.requestLock;}
 });
}
async function run(action,params={}){
 if(busy||recording)return;
 const visual=action==="page-look"||action==="cover-photo"&&state.step===2;
 const local=visual||["manual","undo","redo","free-copy"].includes(action);
 const pending=local?$("#feedback")?.value:"";
 const chat=action==="start"||action==="answer";
 const editing=action==="draft"&&params.note;
 const photo=action==="cover-photo";
 busy=true;warn("");lock(true);
 if(visual)visualBusy(true);
 const msg={draft:"正在生成双语文案，核对费用和授课语言…",confirm:"核对校门实景和人物…",preview:"排版并检查两种画幅…",render:"正在合成双画幅视频并检查成片。请保留本页。","retry-topics":"保留这次访谈，重新整理选题…"};
 msg["prepare-cover"]="正在用已审标题生成 3:4 和 9:16 封面…";
 if(!state?.prepared)msg.preview="正在沿用已选封面，排版两种画幅的完整分镜和配套海报…";
 msg["cover-photo"]="正在为本校照片排版…";
 msg["choose-cover"]="正在保存选中的两种画幅…";
 msg["revise-cover"]=params.quick?"正在重排两种画幅…":"正在按你的意见调整封面，重新生成 3:4 和 9:16…";
 msg["copy-cover"]="正在用这张校门照另存一份可修改的自由稿…";
 if(chat){
   recentRequest=group("pending",user(params.skip?"这一项先不宣传。":params.source||params.answer));
   panel.append(recentRequest);composer.hidden=true;
   document.querySelectorAll(".replies").forEach(el=>el.hidden=true);
 }
 if(!local)progress(chat?"正在梳理你刚才说的重点…":editing?"正在按你的意见改稿，核对页码和中英文…":msg[action]||"读取本机项目…");
 const slow=setTimeout(()=>{
   if((chat||action==="draft"||action==="retry-topics")&&live.querySelector(".phase")&&!live.querySelector(".phase").textContent)
     live.querySelector(".phase").textContent="仍在等待 DeepSeek，连接未建立时会自动重试。请勿重复提交。";
 },4500);
 if(action&&!local)live.scrollIntoView({block:"nearest"});
 try{
   if(action&&pageLoad)await pageLoad;
   const res=photo?await fetch("/cover-photo",{method:"POST",body:params.file,headers:{"X-Desk":token,
      "X-Revision":state.revision,"X-Scene":params.scene,"Content-Type":params.file.type}}):
     action?await fetch(chat?"/chat":"/action",{method:"POST",headers:{"Content-Type":"application/json","X-Desk":token},
      body:JSON.stringify({action,revision:state.revision,...params})}):await fetch("/state");
   const result=chat&&res.ok?await streaming(res):await res.json();
   if(editing&&result.correction){
     editDialog("edit",result.correction.page,{row:result.correction.row,reason:result.error});
     return;
   }
   if(!res.ok||result.error)throw new Error(result.error||"请求失败，请刷新。");
   if(result.token)token=result.token;
   if(visual&&params.note)try{sessionStorage.removeItem($("#visualNote").dataset.noteKey);}catch{}
   if(local)$("dialog[open]")?.close();
   const editor=action==="revise-cover"&&!params.quick?$("#coverNote"):composer.querySelector("textarea");
   if(editor&&state)try{
     sessionStorage.removeItem(editor.dataset.noteKey);
     sessionStorage.removeItem(editor.dataset.noteKey+":page");
   }catch{}
   state=result;
   if(state.step===3)coverResult(action,params);
   live.hidden=true;
   render();
   if(pending&&!params.correcting&&$("#feedback")){
     $("#feedback").value=pending;
     $("#feedback").dispatchEvent(new Event("input"));
   }
   composer.hidden=!composer.children.length;
   const behavior=action&&!matchMedia("(prefers-reduced-motion:reduce)").matches?"smooth":"instant";
   const last=state.step===0&&panel.querySelector(".turn:last-child .assistant");
   if(state.step===2&&(visual||action==="review-page")){
     jumpTo("page-"+params.page);
     if(visual){
       await pageLoad;
       if(viewData?.views[params.page-1])openVisual(params.page);
       toast(photo?"照片已加入本校图库":"第 "+params.page+" 页画面已更新");
     }
   }else if(state.step===3&&$(".cover-studio")){
     $(".cover-studio").scrollIntoView({block:"start",behavior});
   }else if(local&&action!=="free-copy"){
     const focus=state.revisionInfo?.focus;
     const row=focus!==undefined?document.getElementById("page-"+focus):null;
     if(row)row.scrollIntoView({block:"nearest",behavior});
     toast(state.revisionInfo?.note||"已保存");
   }else if(editing&&panel.querySelector(".changed")){
     panel.querySelector(".changed").scrollIntoView({block:"center",behavior});
     const edits=state.revisionInfo?.changes||[];
     const first=edits[0]?.page;
     toast(edits.length===1&&first?"已改第 "+first+" 页":"AI 已更新 "+edits.length+" 处");
   }else if(last){
     last.scrollIntoView({block:"start",behavior});
     if(matchMedia("(pointer:fine)").matches)$("#answer").focus({preventScroll:true});
   }else window.scrollTo({top:0,behavior});
 }catch(e){
   if(recentRequest)recentRequest.remove();
   document.querySelectorAll(".replies").forEach(el=>el.hidden=false);
   const message=e.name==="Error"?e.message:"未能读取工作台，请检查本机服务。你的输入仍保留在此页。";
   const inline=$("dialog[open] .form-error");
   if(inline){inline.hidden=false;inline.textContent=message;inline.scrollIntoView({block:"nearest"});}
   else warn(message);
 }finally{
   clearTimeout(slow);
   recentRequest=null;busy=false;lock(false);live.hidden=true;
   if(visual)visualBusy(false);
   composer.hidden=!composer.children.length;
 }
}
function avatar(){return group("avatar",icon("star"));}
function user(text){return group("user",tag("p",text));}
function assistant(...nodes){return group("assistant",avatar(),group("response",...nodes));}
function footer(title,next,left){
 const primary=btn(title,next,"primary");primary.append(icon("arrow"));
 composer.append(group("row actions",left||btn("上一步",()=>run("back"),"sub"),primary));
}
function pick(list,key){for(const el of list.children)el.setAttribute("aria-pressed",String(el.dataset.key===key));}
function box(id,hint,limit,send,label,storageKey){
 const input=tag("textarea");
 input.id=id;input.maxLength=limit;input.placeholder=hint;input.setAttribute("aria-label",hint);
 const editor=group("editor",input),voice=dictation(input);
 const submit=btn(label,()=>send(input.value.trim()),"primary send");submit.append(icon("send"));
 input.onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing&&input.value.trim()){e.preventDefault();submit.click();}};
 const key=storageKey||"note:"+(id==="feedback"&&state.draftId?state.draftId:state.revision)+":"+id;
 input.dataset.noteKey=key;
 try{
   const old=state.recoverFeedback;
   if(id==="feedback"&&old&&old.draft===state.draftId){
     const prior="note:"+old.revision+":feedback";
     const text=sessionStorage.getItem(prior);
     if(text&&sessionStorage.getItem(key)===null){
       sessionStorage.setItem(key,text);
       sessionStorage.setItem(key+":page",String(old.page));
       sessionStorage.removeItem(prior);
     }
   }
   input.value=sessionStorage.getItem(key)||"";
 }catch{}
 input.oninput=()=>{try{sessionStorage.setItem(key,input.value);}catch{}};
 editor.append(group("row editor-bar",voice,submit));
 return {editor,input,submit};
}
function showHistory(container=panel){
 const turns=state.conversation||[];
 turns.forEach((t,i)=>{
   const active=i===turns.length-1;
   const response=assistant(tag("p",t.reply));
   const bubble=response.lastChild;
   if(t.question)bubble.append(tag("h3",t.question));
   if(active&&t.question&&state.step===0){
     if(i>=1&&Object.values(t.scores).reduce((a,b)=>a+b,0)<60)
       bubble.append(tag("small","现有信息还不够支撑一条有说服力的海报。答不准可以跳过，我们换个有依据的角度。","gap"));
     const replies=group("replies");
     for(const answer of t.options||[])replies.append(btn(answer,()=>{
         const input=$("#answer");
         input.value=t.options.includes(input.value.trim())||!input.value?answer:input.value.trim()+" "+answer;
         input.dispatchEvent(new Event("input"));input.focus();
     },"choice"));
     replies.append(btn("暂不清楚，跳过",()=>run("answer",{skip:true}),"bare"));
     bubble.append(replies);
   }
   container.append(group("turn",user(t.answer),response));
 });
}
function start(){
 if(!state.conversation?.length){
   const title=tag("h1","先聊聊，这个项目好在哪？");
   const greeting=group("intro",group("kicker",icon("star"),tag("strong","BD 访谈")),title,
     tag("p","说说学校、项目和老师提到的优势。我会一次追问一个关键问题，聊清楚后给你两个选题。你选好方向，我再写文案。"));
   const school=tag("input");school.id="school";school.placeholder="学校全名，也可以直接在下面说";school.maxLength=120;
   school.setAttribute("aria-label","学校全名");
   const {editor,input}=box("source","比如，在北京读中文的同时还能备考 CSCA，学校有一笔奖学金……",6000,
     value=>value?run("start",{school:school.value,source:value}):warn("先说说这个项目最吸引你的地方。"),"开始访谈");
   school.value=state.school||"";
   if(!input.value)input.value=state.source||"";
   const field=group("school",tag("b","学校"),school);
   if(state.preset)field.append(btn("载入"+state.preset.school+"完整资料",()=>{
     if((input.value||school.value)&&!window.confirm("将替换当前输入，载入本机已核实的项目资料。"))return;
     school.value=state.preset.school;input.value=state.preset.source;input.dispatchEvent(new Event("input"));input.focus();
   },"bare"));
   panel.append(greeting,field);
   composer.append(editor,tag("small","确认文字后才发送给 DeepSeek。请省去个人身份和联系方式。","privacy"));
 }else{
   showHistory();
   const t=state.conversation.at(-1);
   if(state.planError)panel.append(group("cards",tag("p","访谈已保存。选题还没有通过校验。"+state.planError,"focusline"),
     btn("只重试选题",()=>run("retry-topics"),"sub")));
   const {editor}=box("answer",t.question?"接着说，也可以点上面的选项再修改…":"补充新的情况，或者纠正前面说过的内容…",4000,
     value=>value?run("answer",{answer:value}):warn("请输入这一轮的回答。"),"发送");
   composer.append(editor);
   if(!t.question&&state.topics)composer.append(btn("返回已有选题",()=>run("resume-chat",{chat:state.chat,view:"topics"}),"bare"));
 }
}
function topics(){
 const t=state.conversation?.at(-1);
 if(t){
   const turns=state.conversation.length;
   const history=detail("回看访谈 · "+turns+" 轮",group("log"));
   history.className="chat-record";
   showHistory(history.lastChild);
   panel.append(history);
   const c=t.summary;
   const summary=group("conclusion",group("kicker",icon("note"),tag("b","这轮聊出的结论")));
   for(const [tagName,txt] of [["推荐给",c.audience||t.facts.insight],["为什么",c.reason],["先不说",c.excluded]]){
     if(txt)summary.append(group("summary-line",tag("small",tagName),tag("span",txt)));
   }
   panel.append(summary);
 }
 let code=state.topics.some(t=>t.id===state.code)?state.code:state.topics[0].id;
 panel.append(tag("h2",state.topics.length===2?"这两个角度，先拍哪一个？":state.topics.length===1?"这个角度值得先做":"这次想先做哪个角度？"));
 const cards=group("cards directions");
 state.topics.forEach((item,i)=>{
   const el=btn("",()=>{code=item.id;pick(cards,code);},"option");
   el.dataset.key=item.id;
   el.append(group("row",tag("small",i===0?"建议优先":"另一个角度"),icon("check")),tag("strong",item.title),tag("p",item.why),tag("div",item.cover,"quote"));
   cards.append(el);
 });
 pick(cards,code); panel.append(cards);
 panel.append(tag("small","选好方向后先审中英文稿，再生成两种画幅的封面供你选。","next-note"));
 footer("用这个方向写文案",()=>run("draft",{code}),btn("继续聊",()=>run("back"),"sub"));
}
function design() {
  let ratio="3x4",index=0;
  const toggle=group("row"),pages=group("cards"),img=tag("img"),zoom=link("","");
  const revise=btn("",()=>{
    if(index===0)run("back");
    else run("review-page",{page:index<state.pages.length?index+1:1});
  },"sub");
  zoom.target="_blank";zoom.rel="noopener";zoom.append(img);
  function update(){
    const images=state.images[ratio];
    pick(toggle,ratio);
    pages.replaceChildren();
    images.forEach((item,n)=>{
      const [kind,seq,part]=item.name.split("-");
      const label=!state.prepared&&state.proofLabels?.[n];
      const b=btn(kind==="poster"?"配套海报 "+seq:"第 "+seq+" 页"+(label?" · "+label:part?" · 镜头 "+Number(part):""),()=>{index=n;update();});
      b.dataset.key=String(n);
      pages.append(b);
    });
    pick(pages,String(index));
    zoom.href=img.src=images[index].url;
    img.alt=images[index].name;
    const poster=images[index].name.startsWith("poster-");
    revise.hidden=!poster&&index===images.filter(i=>i.name.startsWith("page-")).length-1;
    revise.textContent=index===0?"改封面":poster||state.prepared?"返回图文审稿":"修改第 "+(index+1)+" 页图文";
    pages.append(revise);
  }
  for(const r of Object.keys(state.images)){
    const b=btn(r.replace("x",":"),()=>{ratio=r;update();});
    b.dataset.key=r;toggle.append(b);
  }
  update();
  const approve=tag("label","","check"),ack=tag("input");
  ack.type="checkbox";
  approve.append(ack,"我已看过两种画幅的整套分镜和海报，"+(!state.prepared&&state.showName?"允许画面展示校名，":"")+"确认这个版本可以出片。");
  if(!state.prepared){
    const card=state.coverCards.concat(state.coverEdits).find(c=>c.key===state.chosenCover);
    panel.append(group("row proof-summary",tag("b",card.title+" · 第 "+(card.number||1)+" 版"),
      tag("small",state.proofLabels.length+" 页 · "+state.proofDuration+" 秒 · 无配音")));
  }
  panel.append(group("row",tag("h1","审核完整设计"),toggle),group("proof",zoom,pages),
    detail("英文发布文案",state.captions.short+"\n\n"+state.captions.full),approve);
  footer("确认并生成视频",()=>ack.checked?run("render",{approvedId:state.proofId,allowSign:ack.checked}):warn("请先确认两套完整设计。"),
    btn("返回选封面",()=>run("back"),"sub"));
}
function delivery(){
  panel.append(tag('h1','制作完成'),tag('p','两种画幅已通过本机质检，可对照播放。','focusline'));
  const watch=group("watch");for(const [ratio,url] of Object.entries(state.videos)){
    const video=tag("video");video.controls=true;video.preload="metadata";video.src=url;
    watch.append(group("cards",video,link(ratio.replace("x",":")+" 视频",url)));
  }
  panel.append(watch);
  panel.append(link("下载发布包 · 视频、封面、海报和发布文案",state.package),tag("small","已保存在本机，未自动发布。"));
}

function sidebar(){
 if(state.step===2)brief.append(pageIndex());
 const last=state.conversation?.at(-1);
 const box=group("paper");
 box.append(group("aside-title",icon("note"),tag("h3","项目底稿")));
 if(state.school)box.append(tag("b",state.school,"school-name"));
 if(!last&&!state.source){
    box.append(tag("small","聊的过程中，我会把这几件事逐项整理好。"));
 }
 if(last||!state.source){
   for(const [k,caption] of Object.entries(state.axes)){
     const text=last?.facts[k];
     const active=last?.focus===k&&state.step===0;
     const mark=group("point"+(active?" active":text?" done":""));
     const dot=tag("span","","symbol");
     if(text)dot.append(icon("check"));
     mark.append(dot,group("point-text",tag("b",caption)));
     if(text)mark.lastChild.append(tag("p",text));
     if(active)mark.lastChild.append(tag("small","正在了解"));
     box.append(mark);
   }
 }
 if(state.source)box.append(detail("核对 BD 原话",state.source));
 if(state.conversation&&state.step>=2){
    box.append(detail("查看访谈记录",state.conversation.map(t=>"BD　"+t.answer+"\n\n助手　"+t.reply+" "+t.question).join("\n\n")));
 }
 if(state.step===2)brief.append(detail("项目底稿与访谈",box));else brief.append(box);
 const recent=group("paper history",group("aside-title",icon("clock"),tag("h3","最近的项目")));
 if(state.preset&&state.hasDraft)recent.append(btn(state.preset.school+" · 待审文案",()=>run("resume-draft"),"history-row"));
 for(const row of state.recent) {
   if(row.id===state.chat)continue;
   const item=btn("",()=>run("resume-chat",{chat:row.id}),"history-row");
   item.append(group("history-label",tag("b",row.school),tag("small",row.time)),tag("small",row.count+" 轮 · "+row.stage));
   recent.append(item);
 }
 if(recent.childElementCount>1)brief.append(recent);
}
function render(){
 document.body.classList.toggle("reviewing",state.step===2);
 document.body.classList.toggle("choosing-cover",state.step===3);
 $("#model").textContent=state.key?(state.voice?"文字与语音已配置":"文字已配置 · 语音未配置"):"未配置 DeepSeek";
 $("#fresh").onclick=()=>run("reset");
 $("nav").replaceChildren(...["BD 访谈",...state.steps,"交付"].map((name,i)=>{
    const el=tag("span"), badge=tag("b",i<state.step?"":String(i+1));
    if(i<state.step){badge.append(icon("check"));el.className="done";}
    el.append(badge,name);
    if(state.step===i)el.setAttribute("aria-current","step");
    return el;
 }));
 panel.replaceChildren();brief.replaceChildren();composer.replaceChildren();
 if(state.school&&(state.step||state.conversation))panel.append(group("eyebrow",tag("b",state.school),
   tag("small",state.step===0?"访谈中 · 第 "+state.conversation.length+" 轮":state.steps[state.step-1]||"交付")));
 [start,topics,copy,cover,design,delivery][state.step]();
 if(state.step!==3)sidebar();
 $("#usage").textContent="本机项目　·　"+(state.voice?"千问语音识别　/　":"")+ "DeepSeek Flash";
}
run();
