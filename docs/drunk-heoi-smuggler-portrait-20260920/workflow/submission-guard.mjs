import {referencePayload} from '/mnt/c/Users/marti/.codex/skills/magnific-unlimited/scripts/reference-input.mjs';
import {modelConfig} from './model-config.mjs';
function checkReferences(references,config){
 const max=config.id==='imagen-nano-banana'?2:config.id==='imagen-nano-banana-2-flash'?1:0;
 if(!Array.isArray(references)||references.length>max)throw Error('Unverified reference count');
 const expected=references.flatMap((ref,index)=>referencePayload(ref.image?.replace(/^creation:/,''),index));
 if(JSON.stringify(references)!==JSON.stringify(expected)||new Set(references.map(ref=>ref.image)).size!==references.length)throw Error('Unverified ordered reference identities');
}
// Exact whitelist from the website's blocked unlimited request on 2026-09-11.
// Never synthesize a request or relax these checks to accommodate a paid variant.
export function checkGenerationRequest(url,method,body,prompt,config=modelConfig(),references=[],imageCount=1){
 const u=new URL(url);
 if(u.origin!=='https://www.magnific.com'||u.pathname!=='/app/api/start-tti-v2'||method!=='POST')throw Error('Unexpected generation destination');
 if(u.searchParams.size!==2||u.searchParams.getAll('lang').length!==1||u.searchParams.get('lang')!=='en_US'||u.searchParams.getAll('user_id').length!==1||!/^\d+$/.test(u.searchParams.get('user_id')||''))throw Error('Unexpected generation URL parameters');
 if(![1,4].includes(imageCount)||(imageCount===4&&config.id!=='imagen-nano-banana'))throw Error('Unverified image count');
 checkReferences(references,config);
 const x=JSON.parse(body);
 const keys=['mode','prompt','references','num_images','aspect_ratio','color_palette','color_palette_id','variations','force_credits'];
 if(Object.keys(x).length!==keys.length||Object.keys(x).some(k=>!keys.includes(k)))throw Error('Generation request schema changed');
 if(x.mode!==config.id||x.prompt!==prompt||!prompt.trim()||!Array.isArray(x.references)||JSON.stringify(x.references)!==JSON.stringify(references)||x.num_images!==imageCount||x.aspect_ratio!==(config.aspectRatio||'16:9')||x.color_palette!==null||x.color_palette_id!==null||x.variations!==false||x.force_credits!==false)throw Error('Generation request is not the verified unlimited configuration');
 return x;
}

export function checkRenderRequest(url,method,body,prompt,family,requestTokens,config=modelConfig(),references=[],imageCount=1){
 const u=new URL(url);
 if(u.origin!=='https://ak-data.magnific.com'||u.pathname!=='/app/api/render/v4'||method!=='POST')throw Error('Unexpected render destination');
 if(u.searchParams.size!==2||u.searchParams.getAll('lang').length!==1||u.searchParams.get('lang')!=='en_US'||u.searchParams.getAll('user_id').length!==1||!/^\d+$/.test(u.searchParams.get('user_id')||''))throw Error('Unexpected render URL parameters');
 const x=JSON.parse(body);
 const keys=['tool','mode','family','prompt','negative_prompt','width','height','seed','aspect_ratio',...(config.resolution?['resolution','thinking_level']:[]),'request_token','force_credits','metadata','smart_prompt','image_index','num_images',...(config.use_google_search_tool===false?['use_google_search_tool']:[]),...(references.length?['image_references']:[])];
 if(Object.keys(x).length!==keys.length||Object.keys(x).some(k=>!keys.includes(k)))throw Error('Render schema changed');
 if(![1,4].includes(imageCount)||(imageCount===4&&config.id!=='imagen-nano-banana'))throw Error('Unverified image count');
 checkReferences(references,config);
 if(references.length&&JSON.stringify(x.image_references)!==JSON.stringify(references))throw Error('Render reference does not match the verified uploads');
 if(x.tool!=='text-to-image'||x.mode!==config.id||x.family!==family||!family||x.prompt!==prompt||!prompt.trim()||x.negative_prompt!==null||x.width!==config.width||x.height!==config.height||!Number.isSafeInteger(x.seed)||x.seed<0||x.aspect_ratio!==(config.aspectRatio||'16:9')||x.resolution!==config.resolution||x.thinking_level!==config.thinking_level||(config.use_google_search_tool===false&&x.use_google_search_tool!==false)||x.force_credits!==false||x.smart_prompt!==false||(!Number.isInteger(x.image_index)||x.image_index<0||x.image_index>=imageCount)||x.num_images!==imageCount||!requestTokens.has(x.request_token))throw Error('Render is not the verified unlimited configuration');
 const m=x.metadata,metaKeys=['inputPrompt','aspectRatio','mode','unlimited','smartPrompt'];
 if(!m||Object.keys(m).length!==metaKeys.length||Object.keys(m).some(k=>!metaKeys.includes(k))||m.inputPrompt!==prompt||m.aspectRatio!==(config.aspectRatio||'16:9')||m.mode!==config.id||m.unlimited!==true||m.smartPrompt!==false)throw Error('Render metadata is not unlimited');
 return x;
}

export function checkUnlimitedResult(body){
 const m=body?.creation?.metadata;
 if(m?.unlimited!==true||m?.creditLedgerTotals?.credits!==0)throw Error('Server did not confirm unlimited with zero consumed credits; do not retry');
 return body.creation;
}
