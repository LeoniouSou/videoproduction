const q=s=>document.querySelector(s), qa=s=>Array.from(document.querySelectorAll(s));
const pop=q('dialog'), pic=q('dialog img');
qa('.gallery button').forEach(b=>b.onclick=()=>{
 const im=b.querySelector('img');
 pic.src=im.src;pic.alt=im.alt;pop.classList.remove('full');pop.showModal();
});
pop.onclick=e=>e.target===pic?pop.classList.toggle('full'):pop.close();
qa('menu button').forEach(b=>b.onclick=()=>{
 const pane=qa('article').find(e=>e.getBoundingClientRect().bottom>135);
 const pos=pane?.getBoundingClientRect().top;
 document.body.dataset.mode=b.dataset.v;
 qa('menu button').forEach(y=>y.setAttribute('aria-pressed',String(y===b)));
 if(pane)scrollBy(0,pane.getBoundingClientRect().top-pos);
});
function show(){
 const id=qa('article').filter(e=>e.getBoundingClientRect().top<innerHeight*.45).pop()?.id||'f1';
 qa('nav a').forEach(a=>a.classList.toggle('sel',a.hash==='#'+id));
}
window.addEventListener('scroll',show,{passive:true});show();
