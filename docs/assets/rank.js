
(function(){
  const box=document.getElementById('ranked'); if(!box) return;
  const q=document.getElementById('filter'), by=document.getElementById('rank-by'), dec=document.getElementById('decade'),
        more=document.getElementById('more'), count=document.getElementById('count'), ul=box.querySelector('ul');
  const unit=box.dataset.unit||'notice';
  fetch(box.dataset.src).then(r=>r.json()).then(d=>{
    const rows=d.rows, base=d.base;           // row: [id, name, notices, first year, last year, place]
    const span=r=>r[4]-r[3], name=(a,b)=>a[1].localeCompare(b[1]);
    const sorters={n:(a,b)=>b[2]-a[2]||span(b)-span(a)||name(a,b), span:(a,b)=>span(b)-span(a)||b[2]-a[2]||name(a,b),
      first:(a,b)=>a[3]-b[3]||b[2]-a[2]||name(a,b), name:name};
    let view=rows, shown=200;
    function li(r,k){
      const el=document.createElement('li'), rank=document.createElement('span'), a=document.createElement('a'), s=document.createElement('span');
      rank.className='rank'; rank.textContent=(k+1)+'.'; a.href=base+r[0]+'.html'; a.textContent=r[1]; s.className='small';
      const yrs=r[3]===r[4]?String(r[3]):r[3]+'–'+r[4];
      s.textContent=' '+r[2]+' '+unit+(r[2]===1?'':'s')+(r[5]?' · '+r[5]:'')+' · '+yrs;
      el.append(rank,' ',a,s); return el;
    }
    function render(){
      ul.replaceChildren(...view.slice(0,shown).map(li));
      more.hidden=view.length<=shown;
      count.textContent=view.length===rows.length?rows.length.toLocaleString()+' in all':
        view.length.toLocaleString()+' of '+rows.length.toLocaleString();
    }
    function apply(){
      const t=q.value.trim().toLowerCase(), d0=dec.value===''?null:+dec.value;
      view=rows.filter(r=>(!t||r[1].toLowerCase().includes(t)||(r[5]||'').toLowerCase().includes(t))&&
                          (d0===null||(r[3]<=d0+9&&r[4]>=d0)));
      view.sort(sorters[by.value]); shown=200; render();
    }
    q.addEventListener('input',apply); by.addEventListener('change',apply); dec.addEventListener('change',apply);
    more.addEventListener('click',()=>{shown+=500; render();});
    box.querySelector('.controls').hidden=false; apply();
  }).catch(()=>{});
})();
