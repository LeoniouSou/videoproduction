async () => {
  // Hairline-only key for each of the two photographic layers. The content
  // inside the contour is the original, unfiltered camera layer.
  const svg = 'http://www.w3.org/2000/svg';
  const defs = document.createElementNS(svg, 'svg');
  defs.setAttribute('width','0'); defs.setAttribute('height','0');
  defs.style.cssText='position:absolute;left:0;top:0';
  defs.innerHTML = `<defs>
    <filter id="avatarKey" x="0%" y="0%" width="100%" height="100%" color-interpolation-filters="sRGB">
      <feColorMatrix in="SourceGraphic" type="matrix"
        values="0 0 .117 0 .051
                0 0 .378 0 .043
                0 0 .995 0 .006
                0 0 0 1 0"/>
    </filter>
  </defs>`;
  document.body.prepend(defs);
  const edge='M288 0 H610 V232 L595 232 L590 206 Q586 172 574 141 Q567 116 552 104 Q528 73 501 71 C460 63 412 72 381 97 C346 120 331 153 334 189 L337 225 Q338 244 320 247 H288 Z';
  function cut(w,h,tr) {
    const a = `<svg xmlns="${svg}" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><filter id="feather" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="3"/></filter><mask id="keep" maskUnits="userSpaceOnUse" x="0" y="0" width="${w}" height="${h}"><rect width="100%" height="100%" fill="white"/><path transform="${tr}" d="${edge}" fill="black" filter="url(#feather)"/></mask><rect width="100%" height="100%" fill="white" mask="url(#keep)"/></svg>`;
    return 'url("data:image/svg+xml,'+encodeURIComponent(a)+'")';
  }
  const tip=document.querySelector('#tip img'); const hair2=tip.cloneNode();
  const url=location.href.split('#')[0];
  const box=document.createElement('div');
  box.style.cssText='position:relative;flex:none;line-height:0;';
  tip.before(box);
  box.append(hair2,tip);
  hair2.style.filter='url("'+url+'#avatarKey")';
  hair2.style.position='absolute'; hair2.style.inset='0 auto auto 0';
  hair2.style.clipPath='inset(9% 32% 59% 31%)';
  tip.style.position='relative';
  tip.style.maskImage=cut(1080,1080,'translate(-14 114) scale(1.222)');
  tip.style.maskSize='100% 100%';
  await Promise.all([hair2.decode(),document.fonts.ready]);
}
