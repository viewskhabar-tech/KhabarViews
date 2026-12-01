// Menu, dark mode, copy link, search page
(function(){
  var td=document.querySelector(".today");
  if(td)try{td.textContent=new Date().toLocaleDateString("en-IN",{weekday:"long",day:"2-digit",month:"long",year:"numeric",timeZone:"Asia/Kolkata"})}catch(e){}
  var b=document.querySelector(".menu"),l=document.getElementById("navlist");
  if(b&&l)b.addEventListener("click",function(){var o=l.classList.toggle("open");b.setAttribute("aria-expanded",o)});
  var t=document.querySelector(".theme");
  if(t)t.addEventListener("click",function(){var d=document.documentElement.classList.toggle("dark");try{localStorage.theme=d?"dark":"light"}catch(e){}});
  document.querySelectorAll(".copy").forEach(function(c){c.addEventListener("click",function(){
    navigator.clipboard&&navigator.clipboard.writeText(c.dataset.url).then(function(){c.textContent="Copied!";setTimeout(function(){c.textContent="Copy link"},1500)})})});
  var box=document.getElementById("results");
  if(box){
    var q=new URLSearchParams(location.search).get("q")||"",inp=document.getElementById("q");
    if(inp)inp.value=q;
    var h=document.querySelector(".story h1");if(h)h.textContent=q?'Results for "'+q+'"':"Search";
    if(!q){box.innerHTML="<p>Type a word in the search box above.</p>";return}
    fetch((document.documentElement.dataset.base||"")+"/search-index.json").then(function(r){return r.json()}).then(function(items){
      var w=q.toLowerCase().split(/\s+/).filter(Boolean);
      var hits=items.filter(function(i){var s=(i.t+" "+i.s+" "+i.c+" "+i.k).toLowerCase();return w.every(function(x){return s.indexOf(x)>-1})});
      var esc=function(s){var d=document.createElement("div");d.textContent=s;return d.innerHTML};
      box.innerHTML=hits.length?hits.map(function(i){return '<article class="card card-sm" style="padding:0 0 16px;margin-bottom:16px;border-bottom:1px solid var(--line)"><span class="kicker">'+esc(i.c)+'</span><h3><a href="'+i.u+'">'+esc(i.t)+'</a></h3><p class="sum">'+esc(i.s)+'</p><p class="meta">'+esc(i.d)+'</p></article>'}).join(""):"<p>No stories matched. Try a shorter word.</p>";
    });
  }
})();
