
const {chromium}=require('playwright');const jobs=require(process.cwd()+'/overlay_jobs.json');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('file://'+process.cwd()+'/overlays.html');await p.evaluate(()=>document.fonts.ready);
for(const j of jobs){await p.setViewportSize({width:j.w,height:j.h});
 await p.evaluate(id=>{document.querySelectorAll('.f,.s').forEach(e=>e.style.display=e.id===id?'block':'none')},j.id);
 await p.waitForTimeout(40);await p.screenshot({path:j.out,omitBackground:true});}
await b.close();})();