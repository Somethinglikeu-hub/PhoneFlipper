(function(){const a=document.createElement("link").relList;if(a&&a.supports&&a.supports("modulepreload"))return;for(const s of document.querySelectorAll('link[rel="modulepreload"]'))i(s);new MutationObserver(s=>{for(const n of s)if(n.type==="childList")for(const o of n.addedNodes)o.tagName==="LINK"&&o.rel==="modulepreload"&&i(o)}).observe(document,{childList:!0,subtree:!0});function t(s){const n={};return s.integrity&&(n.integrity=s.integrity),s.referrerPolicy&&(n.referrerPolicy=s.referrerPolicy),s.crossOrigin==="use-credentials"?n.credentials="include":s.crossOrigin==="anonymous"?n.credentials="omit":n.credentials="same-origin",n}function i(s){if(s.ep)return;s.ep=!0;const n=t(s);fetch(s.href,n)}})();const p="/api";let r=!1;document.querySelectorAll("nav.bottom a").forEach(e=>{e.addEventListener("click",a=>{a.preventDefault();const t=e.dataset.tab;y(t)})});function y(e){document.querySelectorAll(".tab-content").forEach(a=>a.classList.remove("active")),document.querySelectorAll("nav.bottom a").forEach(a=>a.classList.remove("active")),document.getElementById("tab-"+e).classList.add("active"),document.querySelector('[data-tab="'+e+'"]').classList.add("active"),e==="dashboard"?v():e==="storage"?(g(),f()):e==="capabilities"?b():e==="settings"&&h()}async function c(e,a={}){try{return await(await fetch(p+e,{headers:{"Content-Type":"application/json"},...a})).json()}catch(t){return{success:!1,error:t.message}}}async function d(){try{const a=await(await fetch("/health")).json();return r=!0,m(!0),document.getElementById("offlineBanner").classList.add("hidden"),a}catch{return r=!1,m(!1),document.getElementById("offlineBanner").classList.remove("hidden"),null}}function m(e){const a=document.getElementById("statusDot"),t=document.getElementById("statusText");e?(a.classList.add("online"),t.textContent="Backend online",t.style.color="var(--success)"):(a.classList.remove("online"),t.textContent="Backend offline",t.style.color="var(--danger)")}async function v(){var n,o,u;const e=await d();if(!e)return;const[a,t,i]=await Promise.all([c("/capabilities"),c("/storage/devices"),c("/storage/history?limit=5")]);document.getElementById("statUptime").textContent=Math.round(e.uptime_seconds)+"s",document.getElementById("statDevices").textContent=((n=t.data)==null?void 0:n.length)||0,document.getElementById("statHistory").textContent=((o=i.data)==null?void 0:o.length)||0,document.getElementById("statCapabilities").textContent=a.filter(l=>l.status==="available").length+"/"+a.length;const s=document.getElementById("recentActivity");(u=i.data)!=null&&u.length?s.innerHTML=i.data.map(l=>`
          <div class="log-entry ${l.success?"success":"error"}">
            [${new Date(l.timestamp).toLocaleTimeString()}] ${l.module}/${l.action} ${l.target||""} - ${l.result_summary}
          </div>
        `).join(""):s.innerHTML='<div class="log-entry">No recent activity</div>'}async function g(){const e=await c("/storage/devices"),a=document.getElementById("savedDevices");if(!e.success){a.innerHTML=`<div class="log-entry error">Error: ${e.error}</div>`;return}if(e.data.length===0){a.innerHTML='<div class="log-entry">No saved devices</div>';return}a.innerHTML=e.data.map(t=>`
        <div class="device-item">
          <div class="device-info">
            <div class="device-name">${t.name}</div>
            <div class="device-meta">Type: ${t.type} | ID: ${t.id} | ${t.tags.join(", ")||"no tags"}</div>
          </div>
          <button class="btn danger" style="padding:4px 8px;font-size:0.7rem;" onclick="deleteDevice('${t.id}')">Delete</button>
        </div>
      `).join("")}async function f(){const e=await c("/storage/history?limit=50"),a=document.getElementById("historyList");if(!e.success){a.innerHTML=`<div class="log-entry error">Error: ${e.error}</div>`;return}if(e.data.length===0){a.innerHTML='<div class="log-entry">No history</div>';return}a.innerHTML=e.data.map(t=>`
        <div class="device-item">
          <div class="device-info">
            <div class="device-name">${t.module}/${t.action} ${t.target?"| "+t.target:""}</div>
            <div class="device-meta">${t.result_summary} | ${new Date(t.timestamp).toLocaleString()}</div>
          </div>
          <span class="badge ${t.success?"available":"danger"}">${t.success?"OK":"FAIL"}</span>
        </div>
      `).join("")}async function b(){const e=await c("/capabilities"),a=document.getElementById("capabilitiesList");if(!e.length){a.innerHTML='<div class="log-entry">No capabilities data</div>';return}a.innerHTML=e.map(t=>`
        <div class="capability-item">
          <span class="capability-name">${t.module}</span>
          <span class="badge ${t.status}">${t.status.replace("_"," ")}</span>
        </div>
      `).join("")}async function h(){const e=await d(),a=await c("/capabilities"),t=document.getElementById("settingsInfo");t.innerHTML=`
        <div class="capability-item"><span class="capability-name">Backend</span><span class="badge ${r?"available":"danger"}">${r?"Online":"Offline"}</span></div>
        <div class="capability-item"><span class="capability-name">Version</span><span class="badge available">1.0.0</span></div>
        <div class="capability-item"><span class="capability-name">Uptime</span><span class="badge available">${e?Math.round(e.uptime_seconds)+"s":"N/A"}</span></div>
        <div class="capability-item"><span class="capability-name">Available Modules</span><span class="badge available">${a.filter(i=>i.status==="available").length}/${a.length}</span></div>
      `}window.addEventListener("beforeinstallprompt",e=>{e.preventDefault(),document.getElementById("installBtn").hidden=!1,document.getElementById("installMsg").textContent="Tap to install PhoneFlipper"});window.addEventListener("appinstalled",()=>{document.getElementById("installBtn").hidden=!0,document.getElementById("installMsg").textContent="PhoneFlipper installed!"});d();v();setInterval(d,3e4);"serviceWorker"in navigator&&navigator.serviceWorker.register("/sw.js").catch(()=>{});
