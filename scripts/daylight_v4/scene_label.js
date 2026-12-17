// Run after text fitting. A caption stays stationary while its image pans or zooms.
labels => {
  const box = el => el.getBoundingClientRect();
  const obstacles = [...document.querySelectorAll('header,.quick,.panel,.cta,.summary')].map(box);
  for (const el of document.querySelectorAll('h1,.benefit')) {
    const range = document.createRange();
    range.selectNodeContents(el);
    obstacles.push(...[...range.getClientRects()].filter(r => r.width && r.height));
  }
  const overlaps = a => obstacles.some(b => a.right+3 > b.left && a.left-3 < b.right &&
                                           a.bottom+3 > b.top && a.top-3 < b.bottom);
  return [...document.querySelectorAll('figure > img[data-media]')].map(img => {
    const fig = img.parentElement, key = img.dataset.media;
    if (!labels[key]) throw new Error('缺少英文图注 ' + key);
    if (getComputedStyle(fig).position === 'static') fig.style.position = 'relative';
    const tag = document.createElement('figcaption');
    tag.lang = 'en';
    tag.textContent = labels[key];
    tag.style.cssText = 'position:absolute;z-index:1;width:max-content;box-sizing:border-box;' +
      'border-radius:6px;background:rgba(10,24,48,.82);color:#fff;font-weight:700;' +
      'line-height:1.2;letter-spacing:0;text-align:left;text-wrap:balance;';
    fig.append(tag);
    const frame = box(fig);
    const round = fig.matches('.count .place,.blue_award .place');
    const width = Math.min(frame.right,innerWidth) - frame.left;
    const margin = width < 180 ? 6 : 10;
    const panel = fig.matches('.city') && document.querySelector('.panel,.quick');
    const bottom = Math.min(frame.bottom,panel ? box(panel).top : innerHeight)-frame.top;
    const limit = fig.matches('.city,.scholarship .place') ? frame.height * .35 : 0;
    const max = width - 2*margin;
    tag.style.maxWidth = max+'px';
    tag.style.padding = width < 180 ? '3px 5px' : '4px 8px';
    for(let font = width < 180 ? 12 : 13; font >= 11; font--) {
      tag.style.fontSize = font+'px';
      const {width:w,height:h} = box(tag);
      if (tag.scrollWidth > tag.clientWidth+1 || h > font*2.4+9) continue;
      // Start near the lower edge, except in circular crops and full-bleed title covers.
      const start = round ? (bottom-h)*.65 :
        fig.matches('.photo .place') ? document.querySelector('h1').getBoundingClientRect().top-frame.top-h-10 :
        bottom-h-margin;
      for (let y=start; y>=limit+3; y-=3) {
        for (const x of (round ? [width-w-margin] : [margin,width-w-margin])) {
          if (round && Math.hypot(x-frame.width/2,Math.max(Math.abs(y-frame.height/2),
             Math.abs(y+h-frame.height/2))) > frame.width/2-2) continue;
          const left = frame.left+x, top = frame.top+y;
          if (overlaps({left,top,right:left+w,bottom:top+h})) continue;
          tag.style.left = x+'px';
          tag.style.top = y+'px';
          return tag.textContent;
        }
      }
    }
    throw new Error('图注放不下，请缩短英文场景名或调整构图 ' + key);
  });
}
