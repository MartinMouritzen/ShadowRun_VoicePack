// Explicit website configurations, never a generic model or credit fallback.
const configs={
 'nano-banana-2-portrait':{id:'imagen-nano-banana-2-flash',label:'Google Nano Banana 2',quality:'2K · Fast',resolution:'2k',resolutionLabel:'2K',width:1536,height:2048,thinking_level:'minimal',use_google_search_tool:false,provider:'imagen',aspectRatio:'3:4'},
 'nano-banana-original':{id:'imagen-nano-banana',label:'Google Nano Banana',quality:null,width:768,height:1024,provider:'imagen',maxReferences:2,aspectRatio:'3:4'},
 'seedream-5-pro':{id:'seedream-5-pro',label:'Seedream 5 Pro',quality:'1.5K · Fast',resolution:'1.5k',resolutionLabel:'1.5K',width:2560,height:1440,thinking_level:'minimal',provider:null},
 'nano-banana-2':{id:'imagen-nano-banana-2-flash',label:'Google Nano Banana 2',quality:'2K · Fast',resolution:'2k',resolutionLabel:'2K',width:2688,height:1536,thinking_level:'minimal',use_google_search_tool:false,provider:'imagen'}
};
export function modelConfig(name='seedream-5-pro'){
 const c=configs[name];if(!c)throw Error('Unsupported helper model: '+name+'; inspect the live unlimited UI before extending configuration');return Object.freeze({...c});
}
