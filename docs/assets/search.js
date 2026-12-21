
(function(){
  const el=document.getElementById('search'); if(!el || !window.PagefindUI) return;
  const b=JSON.parse(el.dataset.bundles);           // period sites with an index, latest first
  const ui=new PagefindUI({element:'#search', bundlePath:'/'+b[0]+'_search/pagefind/', baseUrl:'/'+b[0]+'/',
    mergeIndex:b.slice(1).map(s=>({bundlePath:'/'+s+'_search/pagefind/', baseUrl:'/'+s+'/'})),
    showImages:false, showSubResults:true, excerptLength:40, pageSize:10, resetStyles:false,
    translations:{placeholder:'Search the text of every issue to 1925'}});
  const q=new URLSearchParams(location.search).get('q'); if(q) ui.triggerSearch(q);
})();
