
const {chromium}=require('playwright');const jobs=require(process.cwd()+'/jobs2.json');
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1080,height:1920}});
await p.goto('file://'+process.cwd()+'/overlays2.html');await p.evaluate(()=>document.fonts.ready);
for(const j of jobs){await p.setViewportSize({width:j.w,height:j.h});
 await p.evaluate(id=>{document.querySelectorAll('.f,.s,.p').forEach(e=>e.style.display=e.id===id?'block':'none')},j.id);
 await p.waitForTimeout(60);await p.screenshot({path:j.out,omitBackground:!!j.t});}
await b.close();})();