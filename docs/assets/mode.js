
(function(){
  const root=document.documentElement, btn=document.getElementById('mode'); if(!btn) return;
  function sync(){const d=root.classList.contains('dark'); btn.textContent=d?'Light mode':'Dark mode'; btn.setAttribute('aria-pressed',d?'true':'false');}
  function set(d){root.classList.toggle('dark',d); try{localStorage.setItem('tube-mode',d?'dark':'light')}catch(e){} sync();}
  sync(); btn.onclick=()=>set(!root.classList.contains('dark'));
  addEventListener('keydown',e=>{if(e.key==='d'&&!e.metaKey&&!e.ctrlKey&&!e.altKey&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) set(!root.classList.contains('dark'));});
})();
