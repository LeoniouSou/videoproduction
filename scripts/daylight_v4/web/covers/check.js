()=>{
  const boxes = nodes => nodes.map(n=>n.getBoundingClientRect());
  const q = sel => document.querySelector(sel);
  const cap = (node, min, tooBig) => {
    let size = parseFloat(getComputedStyle(node).fontSize);
    while(tooBig() && size>min)node.style.fontSize=(size-=.5)+'px';
    if(tooBig())throw Error('请缩短 '+node.textContent);
  };
  const [header,title,benefit,summary,list,cta] = ['header','h1','.benefit','.summary','.list','.cta'].map(q);
  const badge=q('header span');
  cap(badge,13,()=>badge.getBoundingClientRect().left<q('header img').getBoundingClientRect().right+5);
  if(q('.scholarship')){
    const amount=q('.value');
    cap(amount,45,()=>amount.scrollWidth>amount.clientWidth+1||amount.getBoundingClientRect().height>1.1*parseFloat(getComputedStyle(amount).fontSize));
  }
  if(list){
    for(const el of document.querySelectorAll('.option')){
      cap(el,13,()=>el.scrollWidth>el.clientWidth+1);
    }
  }
  const sections=[header,title,benefit,summary,list,cta].filter(Boolean);
  const rects=boxes(sections);
  for (const [i,box] of rects.entries()){
    const node=sections[i];
    if(box.x<-.1||box.right>innerWidth+.1||box.y<-.1||box.bottom>innerHeight+.1||node.scrollWidth>node.clientWidth+2||(node.matches("header,.list,.cta,.summary") && node.scrollHeight>node.clientHeight+2))
      throw Error('构图溢出 '+node.tagName+' '+node.className+' '+node.textContent);
    if(i && rects[i-1].bottom>box.top+.5)
      throw Error('构图区块重叠 '+node.className+' '+(rects[i-1].bottom-box.top)+'px');
  }
  if(q('.count')){
    const photo=q('.place').getBoundingClientRect(),r=photo.width/2;
    for (const node of document.querySelectorAll('h1,.benefit strong,.benefit span')) {
      const range=document.createRange();range.selectNodeContents(node);
      for(const line of range.getClientRects()){
        if(!line.width||!line.height)continue;
        const dx=Math.max(0,photo.left+r-line.right),dy=Math.max(0,photo.top+r-line.bottom,line.top-photo.top-r);
        if(dx*dx+dy*dy<(r+2)**2)throw Error('文字进入圆形实景 '+node.textContent);
      }
    }
  }
}
