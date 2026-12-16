()=>{
  const q = s=>document.querySelector(s);
  const pic=q('.place').getBoundingClientRect();
  const radius=pic.width/2;
  const edge = q('.print') ? 1 : 1.055;
  const clash = (r,scale=1)=>{
    const w=(scale-1)*r.width/2, h=(scale-1)*r.height/2;
    const dx=Math.max(0,pic.left+radius-r.right-w);
    const dy=Math.max(0,pic.top+radius-r.bottom-h,r.top-pic.top-radius-h);
    return r.left-w<6 || r.right+w>innerWidth-6 || dx*dx+dy*dy<(radius+6)**2;
  };
  function fitsHeading(){
    const range=document.createRange(); range.selectNodeContents(q('h1'));
    return Array.from(range.getClientRects()).filter(r=>r.width>0).every(r=>!clash(r));
  }
  function fit(el,min,ok){
    let n=parseFloat(getComputedStyle(el).fontSize);
    while(!ok() && n>min)el.style.fontSize=(n-=.5)+'px';
    if(!ok())throw Error('奖学金封面内容过长或进入照片区域 '+el.textContent);
  }
  fit(q('h1'),q('.print')?22:31,fitsHeading);
  const value=q('.value');
  fit(value,q('.print')?45:64,()=>!clash(value.getBoundingClientRect(),edge));
  const titleSize=parseFloat(getComputedStyle(q('h1')).fontSize);
  if(parseFloat(getComputedStyle(value).fontSize)<1.45*titleSize)throw Error('奖学金额需要比标题更突出');
  for(const node of [q('.what'),q('.condition')]){
    const range=document.createRange();range.selectNodeContents(node);
    if([...range.getClientRects()].some(rect=>clash(rect)))throw Error('奖项或限定条件与照片重叠');
  }
}
