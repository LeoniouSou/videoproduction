() => {
 const q = s => document.querySelector(s);
 const all = s => [...document.querySelectorAll(s)];
 const box = e => e.getBoundingClientRect();
 const tight = el => el.scrollWidth > el.clientWidth + 1;
 const tall = innerHeight > 600;
 const isPoster = !!q(".panel");
 function fit(el, min, bad) {
   let size = parseFloat(getComputedStyle(el).fontSize);
   while (bad() && size > min) {
     size = Math.max(min, size - .5);
     el.style.fontSize = size + "px";
   }
   if (bad()) throw new Error("请缩短，文字超出版面 " + el.innerText);
 }
 const badge = q('header span');
 fit(badge,10,()=>tight(badge) || box(badge).left<box(q('header img')).right+4);
 const head=q("h1");
 const limit = q(".choices,.scene,.album,.overview dl");
 if (head) fit(head, isPoster?22:25, () => tight(head) ||
    box(head).bottom > (limit ? box(limit).top - 11 : box(q(".city")).top + (isPoster?20:38)));
 if(q(".overview")){
   const list=q(".overview dl");
   if (list.scrollHeight>list.clientHeight+1 || all(".overview dt,.overview dd").some(tight))
      throw new Error("总览太长，请精简费用行或备注，保留计费周期及申请条件");
 }
 const value=q(".huge");
 if(value){
   fit(value,22,()=>box(value).width>146);
   for (const parent of all(".fee,.line")) {
     const txt=parent.lastElementChild;
     const bad=()=>box(txt).height>box(parent).height-4 || tight(txt) ||
         [...txt.children].some(tight) || tight(parent);
     for(const child of txt.children) {
       let sz=parseFloat(getComputedStyle(child).fontSize);
       while(bad() && sz>12) child.style.fontSize=(sz-=.5)+"px";
     }
     if(bad()) throw new Error("费用或条件太长 "+txt.innerText);
   }
 }
 for (const el of all(".major h2")) {
   const parent=el.closest(".major");
   fit(el,15,()=>tight(el)||box(el).bottom>box(parent).bottom-5||box(el).top<box(parent).top+5);
 }
 const answer=q(".answer");
 if(answer){
   const img=q(".scene,.album");
   const bottom=box(answer).top-(tall?18:13);
   img.style.height=(bottom-box(img).top)+"px";
   if (box(img).height < (tall?152:116)) throw new Error("条件页文字过长，请分屏");
 }
 if(q("#tip")){
   fit(q("#tip h2"),19,()=>tight(q("#tip h2"))||box(q("#tip")).bottom>box(q(".advice")).top-4);
   fit(q(".advice"),14,()=>tight(q(".advice"))||box(q(".advice")).bottom>box(q(".cta")).top-6);
 }
 if(q(".cta")){
   const b=q(".cta strong"),p=q(".cta p");
   fit(b,13,()=>tight(b) || box(b).width>326);
   fit(p,12,()=>box(p).height>30||tight(p));
 }
 for(const row of all(".option")) fit(row,11,()=>tight(row));
 for(const test of all(".test")) fit(test.lastElementChild,11,()=>tight(test)||box(test).height>box(test.parentElement).height/all(".test").length-3);
 for(const el of all("main,header,h1,h2,h3,p,.option,.test,.options,.tests,.cta,.answer,.fee,.choices,.major")) {
   const f=box(el);
   if(tight(el)||(!el.matches("h1,h2,h3,p") && el.scrollHeight>el.clientHeight+2)||f.top<-.2||f.left<-.2||f.right>360.2||f.bottom>innerHeight+.2)
     throw new Error("检测到溢出 "+el.className+' '+el.innerText.slice(0,80));
 }
 for(const row of all(".tests,.options")) {
   if([...row.children].some(el=>box(el).top<box(row).top-1||box(el).bottom>box(row).bottom+1))
      throw new Error("请缩短海报文案 "+row.innerText);
 }
}
