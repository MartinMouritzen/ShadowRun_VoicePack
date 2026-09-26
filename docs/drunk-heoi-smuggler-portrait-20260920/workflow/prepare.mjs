import {createReferenceInput} from '/mnt/c/Users/marti/.codex/skills/magnific-unlimited/scripts/reference-input.mjs';
import {modelConfig} from './model-config.mjs';
import {checkGenerationRequest,checkRenderRequest,checkUnlimitedResult} from './submission-guard.mjs';
import {launch,shut} from '/mnt/c/Users/marti/.codex/skills/magnific-unlimited/scripts/winchrome.mjs';
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
const args=process.argv.slice(2);
const flag=name=>{const i=args.indexOf(name);return i<0?null:args[i+1];};
const config=modelConfig(flag('--model')||'seedream-5-pro');
const imageCount=Number(flag('--count')||(config.id==='imagen-nano-banana'?4:1));
if(![1,4].includes(imageCount))throw Error('Only counts 1 and 4 are supported');
if(imageCount!==1&&config.id!=='imagen-nano-banana')throw Error('Four-image configuration requires original Nano Banana');
const out=resolve(flag('--out')||'/mnt/c/dev/Unity/Gateborn/Review/MagnificPoc');
const prompt=flag('--prompt-file')?readFileSync(flag('--prompt-file'),'utf8').trim().split(/\r?\n+/).map(line=>line.trim()).join(' '):'';
const probe=args.includes('--probe');
const probeRender=args.includes('--probe-render');
const generate=args.includes('--generate')||probeRender;
if(probe&&generate)throw Error('Choose probe or generation, not both');
const referenceFiles=args.flatMap((arg,index)=>arg==='--reference'?[args[index+1]]:[]);
if(referenceFiles.length>(config.maxReferences||1))throw Error('Too many references for this model');
if(referenceFiles.length&&!['imagen-nano-banana','imagen-nano-banana-2-flash'].includes(config.id))throw Error('Reference generation is validated with --model nano-banana-2');
if(generate&&!prompt)throw Error('Generation requires --prompt-file');
let referenceInput=null,references=[];
const renderSeen=new Set(),renderPending=[],renderRecords=[];
let finishBatch;const batchComplete=new Promise(resolve=>finishBatch=resolve);
let networkArmed=false,networkExpires=0,sentGeneration=false;
let allowedRequestTokens=new Set(),acceptedFamily=null;let signalRenderBlocked;const renderBlockedPromise=new Promise(resolve=>signalRenderBlocked=resolve);let renderResponsePromise;
const report={startedAt:new Date().toISOString(),mode:generate?'generate':probe?'probe':'prepare-only',generationEnabled:generate,blockedRequests:[],blockedClicks:0,steps:[]};
mkdirSync(out,{recursive:true});
let h;
const S={model:'[data-cy="tti-mode-selector-v3-trigger"]',unlimited:'[data-cy="unlimited-mode-toggle-button"]',generate:'[data-cy="generate-button"]',decrease:'[data-cy="decrease-number-images-button"]',increase:'[data-cy="increase-number-images-button"]',editor:'[role="textbox"][contenteditable="true"]'};
function log(step){report.steps.push(step);console.log(step);}
async function clickSelector(page,selector){
 await page.evaluate(sel=>{
  const nodes=[...document.querySelectorAll(sel)].filter(e=>e.getBoundingClientRect().width>0);
  if(nodes.length!==1)throw Error(`Expected one visible ${sel}; found ${nodes.length}`);
  const e=nodes[0];if(e.disabled||e.getAttribute('aria-disabled')==='true')throw Error(`Disabled ${sel}`);
  if(e.matches('[data-cy="generate-button"]'))throw Error('Generation is blocked in preparation mode');
  e.click();
 },selector);
}
async function clickText(page,text){
 await page.evaluate(label=>{
  const nodes=[...document.querySelectorAll('button')].filter(e=>e.innerText.trim()===label&&e.getBoundingClientRect().width>0);
  if(nodes.length!==1)throw Error(`Expected one visible button ${label}; found ${nodes.length}`);
  const e=nodes[0];if(e.disabled||e.getAttribute('aria-disabled')==='true')throw Error(`Disabled ${label}`);
  if(e.matches('[data-cy="generate-button"]'))throw Error('Generation is blocked');e.click();
 },text);
}
async function waitText(page,selector,text){await page.waitForFunction((sel,label)=>document.querySelector(sel)?.innerText.trim()===label,{timeout:12000,polling:200},selector,text);}
async function snapshot(page){
 return page.evaluate(S=>{
  const model=document.querySelector(S.model),toggle=document.querySelector(S.unlimited),generate=document.querySelector(S.generate),dec=document.querySelector(S.decrease);
  const quality=[...document.querySelectorAll('button')].filter(e=>/^\s*(1\.5K|2K)\s*[·.]\s*(Fast|High)\s*$/.test(e.innerText));
  return {url:location.href,model:model?.innerText.trim(),quality:quality.map(e=>e.innerText.trim()),unlimited:toggle?.innerText.trim(),unlimitedDisabled:toggle?.getAttribute('aria-disabled'),unlimitedNativeDisabled:toggle?.disabled,generate:generate?.innerText.trim(),generateDisabled:generate?.disabled,generateIcons:[...(generate?.querySelectorAll('use')||[])].map(e=>e.getAttribute('xlink:href')?.split('#').pop()),countGroup:document.querySelector('[data-cy="number-images-value"]')?.textContent.trim(),prompt:document.querySelector(S.editor)?.innerText,blockedClicks:window.__magnificPrepareBlockedClicks||0};
 },S);
}
try {
 h=await launch({headless:false,width:1280,height:720,timeoutMs:120000});
 report.renderer=h.gpu;report.owner=h.ownership;
 const p=h.page;p.setDefaultTimeout(12000);
 const cdp=await p.createCDPSession();
 const {windowId}=await cdp.send('Browser.getWindowForTarget');
 await cdp.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'minimized'}});
 report.windowBefore=await cdp.send('Browser.getWindowBounds',{windowId});
 if(report.windowBefore.bounds.windowState!=='minimized')throw Error('Chrome did not minimize');
 log('Non-headless Chrome minimized; hardware renderer verified.');
 await p.setBypassServiceWorker(true);
 await p.setRequestInterception(true);
 
 p.on('request',req=>{
  if(referenceInput?.intercept(req))return;
  if(generate&&sentGeneration&&req.method()==='POST'&&req.url().split('?')[0]==='https://ak-data.magnific.com/app/api/render/v4'){
   const raw=req.postData()||'';const hash=createHash('sha256').update(raw).digest('hex');
   let body;try{body=JSON.parse(raw);}catch{void req.abort('blockedbyclient').catch(()=>{});return;}
   const redact=(value)=>Array.isArray(value)?value.map(redact):(value&&typeof value==='object'?Object.fromEntries(Object.entries(value).map(([k,v])=>[k,/token|secret|password|key/i.test(k)?'[redacted]':redact(v)])):value);
   const candidate={url:req.url().split('?')[0],queryKeys:[...new URL(req.url()).searchParams.keys()],hash,body:redact(body)};
   report.renderCandidate=candidate;(report.renderCandidates??=[]).push(candidate);
   if(renderSeen.has(body.image_index)||renderSeen.size>=imageCount){report.duplicateRenderBlocked=true;void req.abort('blockedbyclient').catch(()=>{});return;}
   renderSeen.add(body.image_index);
   console.log('Captured render request fields: '+Object.keys(body).join(', '));
   void (async()=>{
    const deadline=Date.now()+3000;
    while(!acceptedFamily&&Date.now()<deadline&&!h.closed)await new Promise(r=>setTimeout(r,50));
    try{
     if(probeRender)throw Error('Render probe: native request captured, no image submitted');
     const checked=checkRenderRequest(req.url(),req.method(),raw,prompt,acceptedFamily,allowedRequestTokens,config,references,imageCount);
     allowedRequestTokens.delete(checked.request_token);report.renderSent=true;
     const pending=p.waitForResponse(r=>r.request()===req,{timeout:75000}).then(async response=>{
      const body=await response.json();delete body.request_tokens;if(body.creation?.metadata)delete body.creation.metadata.retryInfo;
      const record={status:response.status(),imageIndex:checked.image_index,body};
      renderRecords.push(record);
      const folder=imageCount===1?out:resolve(out,'candidate-'+(checked.image_index+1));mkdirSync(folder,{recursive:true});
      writeFileSync(resolve(folder,'render-response.json'),JSON.stringify(record,null,2));
      writeFileSync(resolve(out,'batch-render-responses.json'),JSON.stringify(renderRecords,null,2));
      if(!response.ok())throw Error('Render HTTP '+response.status());checkUnlimitedResult(body);
      console.log('Verified candidate '+(checked.image_index+1)+'/'+imageCount+': '+body.creation.identifier+', zero paid credits.');
      if(renderRecords.length===imageCount)finishBatch({records:renderRecords});
     }).catch(error=>finishBatch({waitError:error.message}));renderPending.push(pending);
     console.log('Verified render request: '+config.label+' '+(config.resolution||'native 3:4')+', unlimited true, force_credits false, batch '+imageCount+'.');
     await req.continue();
    }catch(error){report.renderBlocked=true;report.renderError=error.message;await req.abort('blockedbyclient');signalRenderBlocked({waitError:'Render explicitly blocked locally: '+error.message});}
   })().catch(e=>{report.renderError=e.message;});return;
  }

  if(generate&&networkArmed&&!sentGeneration&&Date.now()<networkExpires&&req.url().split('?')[0]==='https://www.magnific.com/app/api/start-tti-v2'){
   try{
    const body=checkGenerationRequest(req.url(),req.method(),req.postData(),prompt,config,references,imageCount);
    sentGeneration=true;networkArmed=false;report.submittedRequest={url:req.url(),body,at:new Date().toISOString()};
    writeFileSync(resolve(out,'submission-ledger.json'),JSON.stringify({state:'sent-once',request:report.submittedRequest},null,2));
    void req.continue().catch(error=>{report.transportError=error.message;});return;
   }catch(error){report.requestGuardError=error.message;networkArmed=false;}
  }
  if(!['GET','HEAD','OPTIONS'].includes(req.method())){
   const u=new URL(req.url());report.blockedRequests.push({method:req.method(),url:u.origin+u.pathname,...(u.pathname==='/app/api/start-tti-v2'?{query:req.url().slice((u.origin+u.pathname).length),gate:{generate,networkArmed,sentGeneration,timeRemaining:networkExpires-Date.now()}}:{}),at:new Date().toISOString(),...(probe&&req.postData()?.includes(prompt)&&prompt?{body:req.postData()}: {})});void req.abort('blockedbyclient').catch(()=>{});
  }else if(['media'].includes(req.resourceType()))void req.abort('blockedbyclient').catch(()=>{});
  else void req.continue().catch(()=>{});
 });
 await p.evaluateOnNewDocument(()=>{
  window.__magnificPrepareBlockedClicks=0;
  document.addEventListener('click',e=>{if(e.target instanceof Element&&e.target.closest('[data-cy="generate-button"]')){if(window.__magnificSubmitOnce===true){window.__magnificSubmitOnce=false;return;}e.preventDefault();e.stopImmediatePropagation();window.__magnificPrepareBlockedClicks++;}},true);
  document.addEventListener('submit',e=>{e.preventDefault();e.stopImmediatePropagation();window.__magnificPrepareBlockedClicks++;},true);
  document.addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();e.stopImmediatePropagation();}},true);
  document.addEventListener('play',e=>{if(e.target instanceof HTMLMediaElement)e.target.pause();},true);
 });
 await p.goto('https://www.magnific.com/app/ai-image-generator',{waitUntil:'domcontentloaded'});
 await p.waitForSelector(S.model,{timeout:25000});
 await p.waitForFunction(()=>!document.body.innerText.includes('403'),{timeout:1000,polling:100});
 report.initial=await snapshot(p);log('Signed-in generator accessible while minimized.');
 if(report.initial.model!==config.label){
  await clickSelector(p,S.model);
  await p.waitForFunction(()=>document.querySelector('[data-cy="model-options-more-models"]')||document.body.innerText.includes('ALL MODELS'),{timeout:12000,polling:200});
  if(await p.$('[data-cy="model-options-more-models"]'))await clickSelector(p,'[data-cy="model-options-more-models"]');
  if(config.provider){
   await p.waitForSelector(`[data-cy="tti-model-selector-popover-provider-${config.provider}"]`);
   await clickSelector(p,`[data-cy="tti-model-selector-popover-provider-${config.provider}"]`);
  }
  const choice=`[data-cy="tti-model-selector-popover-${config.provider?'provider-model':'model'}-${config.id}"]`;
  await p.waitForSelector(choice);await clickSelector(p,choice);await waitText(p,S.model,config.label);
 }
 if(config.quality) await p.waitForSelector('[data-cy="image-output-axes-trigger"]');
 let s=await snapshot(p);
 if(config.quality&&s.quality.length!==1)throw Error('Could not identify quality control');
 if(config.quality&&s.quality[0]!==config.quality){
  await clickSelector(p,'[data-cy="image-output-axes-trigger"]');
  await p.waitForFunction(label=>[...document.querySelectorAll('button')].some(e=>e.innerText.trim()===label),{polling:200},config.resolutionLabel);
  await clickText(p,config.resolutionLabel);
  const fastVisible=await p.evaluate(()=>[...document.querySelectorAll('button')].some(e=>e.innerText.trim()==='Fast'&&e.getBoundingClientRect().width));
  if(!fastVisible)await clickSelector(p,'[data-cy="image-output-axes-trigger"]');
  await clickText(p,'Fast');
  await waitText(p,'[data-cy="image-output-axes-trigger"]',config.quality);
  const stillOpen=await p.evaluate(()=>[...document.querySelectorAll('button')].some(e=>e.innerText.trim()==='Fast'&&e.getBoundingClientRect().width));
  if(stillOpen)await clickSelector(p,'[data-cy="image-output-axes-trigger"]');
 }
 log('Selected '+config.label+', '+(config.quality||'native output')+'.');
 if(prompt){
  await p.evaluate(({sel,text})=>{
   const e=document.querySelector(sel);if(!e)throw Error('Prompt editor missing');
   e.focus();const r=document.createRange();r.selectNodeContents(e);const s=getSelection();s.removeAllRanges();s.addRange(r);
   if(!document.execCommand('insertText',false,text))throw Error('Prompt insertion failed');
  },{sel:S.editor,text:prompt});
  await p.waitForFunction((sel,text)=>document.querySelector(sel)?.innerText.trim()===text,{polling:100},S.editor,prompt);
 }
 for(const [index,file] of referenceFiles.entries()){referenceInput=createReferenceInput(p,file,out,report,index);references.push(...await referenceInput.upload());}
 if(config.aspectRatio&&await p.$eval('[data-cy="image-aspect-ratio-input"]',e=>e.innerText.trim())!==config.aspectRatio){
  await clickSelector(p,'[data-cy="image-aspect-ratio-input"]');
  await p.waitForSelector(`[data-cy="popover-option-${config.aspectRatio}"]`);
  await clickSelector(p,`[data-cy="popover-option-${config.aspectRatio}"]`);
 }
 await p.waitForFunction(sel=>{const e=document.querySelector(sel);return e&&!e.disabled&&e.getAttribute('aria-disabled')!=='true';},{timeout:12000,polling:200},S.unlimited);
 report.controlDetails=await p.evaluate(S=>Object.fromEntries(Object.entries(S).filter(([k])=>['unlimited','generate','increase','decrease'].includes(k)).map(([k,s])=>[k,document.querySelector(s)?.parentElement.outerHTML])),S);
 // Decrease until the UI reports its minimum. Never infer image count from unrelated text.
 for(let i=0;i<8;i++){
  const disabled=await p.$eval(S.decrease,e=>e.disabled||e.getAttribute('aria-disabled')==='true');
  if(disabled)break;
  await clickSelector(p,S.decrease);await new Promise(r=>setTimeout(r,100));
 }
 for(let i=0;i<4;i++){if((await snapshot(p)).countGroup===String(imageCount))break;await clickSelector(p,S.increase);await new Promise(r=>setTimeout(r,100));}
 await p.waitForFunction(sel=>{const e=document.querySelector(sel);return e&&!e.disabled&&e.getAttribute('aria-disabled')!=='true';},{timeout:12000,polling:200},S.unlimited);
 s=await snapshot(p);
 if(s.unlimited==='OFF'){await clickSelector(p,S.unlimited);await waitText(p,S.unlimited,'ON');}
 const smartSelector='[data-cy="smart-prompt-toggle"]';
 const smartOn=await p.$eval(smartSelector,e=>!!e.querySelector('.translate-x-4'));
 if(smartOn){await clickSelector(p,smartSelector);await p.waitForFunction(sel=>!document.querySelector(sel)?.querySelector('.translate-x-4'),{polling:100},smartSelector);}
 if(prompt)await p.waitForFunction(sel=>{const e=document.querySelector(sel);return e&&!e.disabled&&e.innerText.trim()==='Generate\nUnlimited';},{timeout:15000,polling:200},S.generate);
 await cdp.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'minimized'}});
 report.final=await snapshot(p);
 report.windowAfter=await cdp.send('Browser.getWindowBounds',{windowId});
 if(report.final.model!==config.label||(config.quality?(report.final.quality.length!==1||report.final.quality[0]!==config.quality):report.final.quality.length!==0)||report.final.unlimited!=='ON'||report.final.unlimitedDisabled==='true'||report.final.unlimitedNativeDisabled||report.final.countGroup!==String(imageCount)||report.windowAfter.bounds.windowState!=='minimized')throw Error('Final preparation checks failed');
 report.blockedClicks=report.final.blockedClicks;report.success=true;log('Unlimited ON verified in minimized Chrome.');
 if(probe||generate){
  if(!prompt)throw Error('A prompt file is required for a request probe');
  let responsePromise;
  if(generate){
   writeFileSync(resolve(out,'submission-ledger.json'),JSON.stringify({state:'submission-attempt-started',at:new Date().toISOString()},null,2),{flag:'wx'});
   responsePromise=p.waitForResponse(r=>r.url().split('?')[0]==='https://www.magnific.com/app/api/start-tti-v2'&&r.request().method()==='POST',{timeout:30000}).catch(error=>({waitError:error.message}));

   networkArmed=true;networkExpires=Date.now()+25000;
  }
  report.preSubmitProof=await p.evaluate(({S,prompt,config,referenceCount,imageCount})=>{
   const one=sel=>{const all=[...document.querySelectorAll(sel)].filter(e=>e.getBoundingClientRect().width>0);if(all.length!==1)throw Error('Ambiguous control '+sel);return all[0];};
   const model=one(S.model),unlimited=one(S.unlimited),generate=one(S.generate),dec=one(S.decrease),editor=one(S.editor);
   const quality=[...document.querySelectorAll('button')].filter(e=>/^\s*(1\.5K|2K)\s*·\s*(Fast|High)\s*$/.test(e.innerText));
   if(model.innerText.trim()!==config.label||(config.quality?(quality.length!==1||quality[0].innerText.trim()!==config.quality):quality.length!==0)||unlimited.innerText.trim()!=='ON'||unlimited.getAttribute('aria-disabled')!=='false'||unlimited.disabled||document.querySelector('[data-cy="number-images-value"]').textContent.trim()!==String(imageCount)||editor.innerText.trim()!==prompt||generate.disabled||generate.innerText.trim()!=='Generate\nUnlimited'||![...generate.querySelectorAll('use')].some(e=>e.getAttribute('xlink:href')?.endsWith('#infinity')))throw Error('Atomic unlimited submission checks failed');
   if(one('[data-cy="image-aspect-ratio-input"]').innerText.trim()!==(config.aspectRatio||'16:9')||one('[data-cy="smart-prompt-toggle"]').querySelector('.translate-x-4'))throw Error('Aspect ratio or AI prompt changed');
   const referenceText=one('[data-cy="image-references-input"]').innerText;if(!new RegExp('\\b'+referenceCount+'/\\d+\\b').test(referenceText))throw Error('Reference count changed');
   const proof={references:referenceCount,model:model.innerText.trim(),quality:quality[0]?.innerText.trim()||null,unlimited:unlimited.innerText.trim(),count:imageCount,button:generate.innerText.trim()};
   window.__magnificSubmitOnce=true;try{generate.click();}finally{window.__magnificSubmitOnce=false;}return proof;
  },{S,prompt,config,referenceCount:references.length,imageCount});
  if(generate){
   const response=await responsePromise;networkArmed=false;
   if(response.waitError)throw Error('Submission outcome uncertain: '+response.waitError+'; do not resubmit');
   const responseBody=await response.json();if(responseBody.force_credits===false){allowedRequestTokens=new Set(responseBody.request_tokens||[]);acceptedFamily=responseBody.family;}delete responseBody.request_tokens;report.response={status:response.status(),body:responseBody};
   writeFileSync(resolve(out,'submission-ledger.json'),JSON.stringify({state:'responded',request:report.submittedRequest,response:report.response},null,2));
   if(!response.ok())throw Error('Generation request returned HTTP '+response.status()+'; do not resubmit');
   if(report.response.body.force_credits!==false)throw Error('Server did not confirm force_credits false');
   log('One verified unlimited initialization accepted through the website.');
   let batchTimeout;
   const result=await Promise.race([batchComplete,renderBlockedPromise,new Promise(resolve=>{batchTimeout=setTimeout(()=>resolve({waitError:'Batch outcome uncertain; inspect saved creation responses, do not resubmit'}),75000);})]);
   clearTimeout(batchTimeout);
   if(result.waitError)throw Error(result.waitError);
   report.renderResponses=result.records;
   if(new Set(result.records.map(r=>r.body.creation.identifier)).size!==imageCount)throw Error('Repeated creation identity in batch');
  }
  await new Promise(r=>setTimeout(r,1500));
  report.postProbeText=(await p.evaluate(()=>document.body.innerText)).slice(0,3000);
  if(probe)log('Request probe complete. Generation writes were blocked; requested reference uploads were verified.');
 }

} catch(e){report.success=false;report.error=e.message;process.exitCode=1;console.error('STOP:',e.message);if(h&&!h.closed)try{report.final=await snapshot(h.page);report.pageText=(await h.page.evaluate(()=>document.body.innerText)).slice(-4500);}catch{}}
finally{await shut(h);report.finishedAt=new Date().toISOString();writeFileSync(resolve(out,'prepare-report.json'),JSON.stringify(report,null,2));console.log('REPORT',resolve(out,'prepare-report.json'));}
