({kind,frames,fps}) => {
  const all = sel => [...document.querySelectorAll(sel)];
  const clamp = x => Math.max(0,Math.min(1,x));
  const ease = x => 1-(1-clamp(x))**3;
  const photos = all('figure img');
  for(const img of photos) img.dataset.still = img.src;
  const title = all('h1, #tip');
  const items = all('.major,.answer,.album figure,.advice,.cta');
  const price = all('.huge');
  const strokes = all('em svg');
  const out = document.createElement("div");
  out.style.cssText = "position:fixed;inset:0;pointer-events:none;z-index:30;background:#edf3ff";
  if(kind==="tip") out.style.background = "#2160fb";
  document.body.append(out);
  function lift(el,x,dy) {
    const rest = 1-ease(x);
    el.style.opacity = 1-rest;
    el.style.transform = rest ? 'translateY('+(rest*dy)+'px)' : '';
  }
  window.drawFrame = async ({frame,sources}) => {
    const t = frame/fps;
    const left = (frames-frame-1)/fps;
    if(kind!=="cover"){
      title.forEach(el=>lift(el,(t+.08)/.38,12));
      items.forEach((el,i)=>lift(el,(t-.07-i*.065)/.42,18));
      strokes.forEach(el=>el.style.clipPath='inset(0 '+((1-ease((t-.15)/.45))*100)+'% 0 0)');
    }
    const pulse = Math.sin(Math.PI*clamp(t/.72))**2;
    price.forEach(el=>el.style.transform='scale('+(1+.055*pulse)+')');
    await Promise.all(photos.map(async img=>{
      const url = sources[img.dataset.media] || img.dataset.still;
      const push = kind==="cover" ? pulse : 1-ease(t/.85);
      img.style.transform='scale('+(Number(img.dataset.scale)*(1+.035*push))+')';
      if (url!==img.src) {
        img.src=url;
        await img.decode();
      }
    }));
    const fade = ease(1-left/.24);
    out.style.opacity = kind==="tip" ? 1 : .52*fade;
    if(kind==="tip") out.style.transform='translateY('+(100*(1-fade))+'%)';
  };
}
