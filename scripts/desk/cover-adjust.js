// Runs only in the local export browser, after compose() has fitted the original.
({skin,tune})=>{
  const $=id=>document.getElementById(id);
  const a=$("lead"),b=$("payoff"),photo=$("photo"),area=document.querySelector("section");
  const type=skin.startsWith("type"),blue=skin==="blue",light=skin==="light"||skin==="type";
  const {zoom=100,x,y,align,focus,accent,size=100}=tune;
  if(!type){
    const [px,py]=photo.style.objectPosition.split(" ");
    const pos=(x==null?px:x+"%")+" "+(y==null?py:y+"%");
    photo.style.objectPosition=pos;
    photo.style.transformOrigin=pos;
    photo.style.transform="scale("+(zoom/100)+")";
  }
  if(skin==="bottom"){
    area.style.top="auto";area.style.bottom="13%";area.style.justifyContent="end";
    const shade=document.createElement("style");
    shade.textContent=".full figure:after{background:linear-gradient(#001841b0,transparent 32%,#001a4488 55%,#031d46f7 95%)}";
    document.head.append(shade);
  }
  if(align)for(const el of [a,b]){
    el.style.textAlign=align;
    if(blue)el.style.justifyContent={left:"start",center:"center",right:"end"}[align];
  }
  const emphasis=b.hidden||focus==="lead"?a:b;
  if(focus==="lead"&&!b.hidden){
    const first=getComputedStyle(a).color;
    a.style.color=getComputedStyle(b).color;b.style.color=first;
    if(skin==="light")b.querySelector("span").style.background="none";
  }
  if(accent){
    // Use a darker ink or a contrasting backing on white.
    const colors=light?{blue:"#124ddc",gold:"#915503",mint:"#00705b",white:"#fff",orange:"#bc4700",red:"#bf182b"}
      :{blue:"#a6e5ff",gold:"#ffda62",mint:"#86ffde",white:"#fff",orange:"#ffbf82",red:"#ffafb2"};
    emphasis.style.color=colors[accent];
    if(light&&accent==="white"){emphasis.style.background="#0b306a";emphasis.style.borderRadius="6px";}
    if(light&&emphasis===b)b.querySelector("span").style.background="none";
  }
  if(size!==100||focus||accent||align){
    const multiplier=size/100;
    const prior=[a,b].map(p=>parseFloat(p.style.fontSize)||32);
    const weights=focus==="lead"?[1.32,.67]:focus==="payoff"?[.8,1.22]:[1,1];
    if(focus==="lead")prior[1]=Math.min(prior[1],prior[0]*1.4);
    if(focus==="even")prior.fill((prior[0]+prior[1])/2);
    for(const p of [a,b]){
      p.style.flexShrink="0";
      p.style.overflowWrap="normal";
    }
    if(!blue&&size>100){
      area.style.gap="6px";
      if(skin==="full"||skin==="bottom")area.style.height="43%";
      if(skin==="light"){area.style.top="14%";area.style.height="41%";}
    }
    const fits=el=>{
      if(el.hidden)return true;
      const r=document.createRange();r.selectNodeContents(el);
      const box=r.getBoundingClientRect();
      return box.left>=8&&box.right<=352&&el.scrollWidth<=el.clientWidth+1&&
        (!blue||box.height<=el.clientHeight+2)&&box.top>=$("logo").getBoundingClientRect().bottom+2&&
        box.bottom<innerHeight-7;
    };
    let ok=false;
    for(let factor=1;factor>.36;factor-=.015){
      for(const [i,p] of [a,b].entries()){
        if(p.hidden)continue;
        const font=prior[i]*multiplier*weights[i]*factor;
        p.style.fontSize=Math.max(13,font).toFixed(1)+"px";
        p.style.lineHeight=size>100?"1.025":"";
        if(size>100)p.style.letterSpacing="-.055em";
      }
      // Range includes the font's ascenders and descenders, even outside the line box.
      const used=a.offsetHeight+(b.hidden?0:b.offsetHeight+parseFloat(getComputedStyle(area).gap));
      if(fits(a)&&fits(b)&&(blue||used<=area.clientHeight)){ok=true;break;}
    }
    if(!ok)throw Error("Title does not fit");
  }
}
