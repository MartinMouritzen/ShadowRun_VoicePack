import {launch,shut} from '/mnt/c/Users/marti/.codex/skills/magnific-unlimited/scripts/winchrome.mjs';
import {readFileSync,writeFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const root='/home/mmo/dev/voices', out=root+'/games/shadowrun/docs/drunk-heoi-smuggler-portrait-20260920';
const brief=JSON.parse(readFileSync(root+'/games/shadowrun/app/data/hk/portrait_briefs.json')).name_drunkheoismuggler;
const pick=JSON.parse(readFileSync(root+'/games/shadowrun/app/data/hk/portrait_picks.json')).name_drunkheoismuggler;
let h; const requests=[],errors=[];
try {
 h=await launch({headless:true,width:1280,height:720,timeoutMs:120000});
 const p=h.page;
 await p.setBypassServiceWorker(true); await p.setRequestInterception(true);
 p.on('pageerror',e=>errors.push(e.message));
 p.on('request',r=>{
  if(!['GET','HEAD','OPTIONS'].includes(r.method())) {
   requests.push({url:r.url(),body:JSON.parse(r.postData()||'{}')});
   return void r.respond({status:409,contentType:'application/json',body:JSON.stringify({error:'Validation intercepted this request. No generation or write occurred.'})});
  }
  if(r.url().includes('/api/portrait/models'))return void r.respond({status:200,contentType:'application/json',body:JSON.stringify({models:[{slug:brief.model,name:'Google Nano Banana 2'}],current:brief.model})});
  if(r.resourceType()==='media')return void r.abort();
  void r.continue();
 });
 await p.goto('http://localhost:3719/lab/lab.html?game=srr-hk#name_drunkheoismuggler',{waitUntil:'domcontentloaded'});
 await p.waitForFunction(()=>typeof chars==='function'&&chars().name_drunkheoismuggler&&document.querySelector('.prow'),{timeout:40000,polling:200});
 await p.evaluate(()=>show('name_drunkheoismuggler'));
 assert.equal(await p.evaluate(()=>PPICKS.name_drunkheoismuggler),pick);
 assert.equal(await p.evaluate(()=>!!chars().name_drunkheoismuggler.portraitFile),false);
 await p.waitForFunction(file=>[...document.querySelectorAll('.pcard.on img')].some(i=>decodeURIComponent(i.src).includes(file)&&i.naturalWidth>0),{timeout:15000,polling:200},pick);
 const pickerChecks=[];
 async function checkPicker(cid,kind,segKey=null) {
  await p.evaluate(({cid,segKey})=>{show(cid);openPicker(segKey);},{cid,segKey});
  const expected=await p.evaluate(cid=>effPortrait(chars()[cid]),cid);
  assert.equal(expected.kind,kind);
  if(expected.src) {
   await p.waitForFunction(()=>document.querySelector('#vpref .vp-ref-portrait')?.naturalWidth>0,{timeout:15000,polling:200});
   assert.equal(await p.$eval('#vpref .vp-ref-portrait',i=>i.getAttribute('src')),expected.src);
  } else {assert.equal(await p.$$eval('#vpref .vp-ref-portrait',r=>r.length),0);assert(await p.$eval('#vpref .ph',e=>e.textContent.length>0));}
  pickerChecks.push({cid,kind,segment:segKey,src:expected.src});
  if(cid==='name_drunkheoismuggler'&&!segKey&&expected.src.includes(pick))await h.capture({path:'/mnt/c/dev/voices/Review/Drunk-Heoi-Smuggler-20260920/voice-picker.png'});
  await p.evaluate(()=>VoicePicker.close());
 }
 await checkPicker('name_drunkheoismuggler','generated');
 await p.evaluate(()=>show('name_drunkheoismuggler'));
 await p.evaluate(()=>openGen('name_drunkheoismuggler'));
 assert.equal(await p.$eval('#genprompt',e=>e.value),brief.prompt);
 const selected=await p.evaluate(()=>selectedRefs('name_drunkheoismuggler').map(r=>r.id.split(':').slice(1).join(':')));
 assert.deepEqual(selected,brief.refs.map(r=>r.path));
 assert.equal(await p.$eval('#genmodel',e=>e.value),brief.model);
 await p.evaluate(()=>{document.querySelector('details.portrait-source').open=true;for(const i of document.querySelectorAll('details.portrait-source img'))i.loading='eager';document.querySelector('details.portrait-source img')?.scrollIntoView({block:'center'});});
 const source=await p.$eval('details.portrait-source',e=>e.innerText);
 assert(source.includes(brief.designChoices));assert(source.includes(brief.latestCorrection));
 await p.waitForFunction(()=>[...document.querySelectorAll('details.portrait-source img')].every(i=>i.complete&&i.naturalWidth>0),{timeout:15000,polling:200});
 await p.evaluate(()=>{document.querySelector('details.portrait-source').open=false;GENOPEN=null;show('name_drunkheoismuggler');});
 await p.evaluate(()=>document.querySelector('#main').scrollTop=0);
 await h.capture({path:'/mnt/c/dev/voices/Review/Drunk-Heoi-Smuggler-20260920/voice-lab.png'});
 await p.evaluate(()=>openGen('name_drunkheoismuggler'));
 await p.evaluate(()=>runGen('name_drunkheoismuggler'));
 const retakes=requests.filter(r=>new URL(r.url).pathname==='/api/portrait/generate');
 assert.equal(retakes.length,1);
 console.log('Intercepted endpoints: '+requests.map(r=>new URL(r.url).pathname).join(', '));
 assert(retakes[0].url.includes('/api/portrait/generate'));
 assert.deepEqual(retakes[0].body,{game:'srr-hk',charId:'name_drunkheoismuggler',briefId:'name_drunkheoismuggler',prompt:brief.prompt,refs:selected,model:brief.model});
 assert.deepEqual(errors,[]);
 writeFileSync(out+'/voice-lab-validation.json',JSON.stringify({pickerChecks,selectedPortrait:pick,selectedPortraitLoaded:true,modelSourceLoaded:true,designChoicesVisible:true,correctionVisible:true,promptMatches:true,model:brief.model,references:selected,interceptedGeneration:retakes[0],realWrites:0,errors,renderer:h.gpu},null,2));
 console.log('PASS: selected portrait, model source, correction, prompt, reference order, and intercepted retake request.');
} catch(e) {if(h&&!h.closed){console.log(JSON.stringify(await h.page.evaluate(()=>({title:document.title,text:document.querySelector('#main')?.innerText.slice(0,1000),images:[...document.querySelectorAll('.prow img')].map(i=>({src:i.src,width:i.naturalWidth,complete:i.complete}))}))));await h.capture({path:'/mnt/c/dev/voices/Review/Drunk-Heoi-Smuggler-20260920/ui-diagnostic.png'});}throw e;} finally {await shut(h);}
