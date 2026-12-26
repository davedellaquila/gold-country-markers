/* Self-update check for the markers browser (Dave, Dec 6, 2026 \u2014 inherited
   behavior on every database page, alongside pull-to-refresh): iOS
   home-screen apps have no working reload and their cache survives
   force-quit, so each page checks the site build itself. Every generated
   page carries window.__GC_BUILD__; this script fetches /version.json with
   cache:'no-store' on load and on every return to the foreground, and when
   the served build differs it reloads ONCE through a cache-busted ?v= URL.
   The buster carries a unique r= token per reload (Dec 26, 2026 fix): a
   fixed ?v= URL is served straight from the browser's HTTP cache on the
   second navigation, so the pill's tap reloaded the same stale page
   forever \u2014 every reload now uses a URL the browser has never seen.
   A session guard makes a second reload for the same build impossible; if
   the copy is somehow still stale after that, a quiet pill offers the
   refresh by tap. */
(function(){
  var GUARD = 'gcdb.reloadedFor';
  function bustUrl(v){ return location.pathname + '?v=' + v + '&r=' + Date.now() + location.hash; }
  function showPill(v){
    if(document.getElementById('upd-pill')) return;
    var b = document.createElement('button');
    b.id = 'upd-pill'; b.type = 'button'; b.textContent = 'New version \u2014 tap to refresh';
    b.style.cssText = 'position:fixed;left:50%;transform:translateX(-50%);bottom:18px;z-index:9999;background:#1d1a16;color:#f7f1e5;border:none;border-radius:999px;padding:11px 18px;font-size:14px;font-weight:600;box-shadow:0 4px 18px rgba(0,0,0,.35);cursor:pointer';
    b.addEventListener('click', function(){ try{ sessionStorage.setItem(GUARD, v); }catch(e){} location.replace(bustUrl(v)); });
    document.body.appendChild(b);
  }
  function check(){
    if(!window.fetch || !window.__GC_BUILD__) return;
    fetch('/version.json', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
      var v = j && j.build;
      if(!v || v === window.__GC_BUILD__) return;
      var seen = null; try{ seen = sessionStorage.getItem(GUARD); }catch(e){}
      if(seen === v){ showPill(v); return; }
      try{ sessionStorage.setItem(GUARD, v); }catch(e){}
      location.replace(bustUrl(v));
    }).catch(function(){});
  }
  check();
  document.addEventListener('visibilitychange', function(){ if(!document.hidden) check(); });
  window.addEventListener('pageshow', function(e){ if(e.persisted) check(); });
})();
