// Diagnostic alternative: pair only component RNG inputs. Date, clocks, native
// event delivery, timers and MessageChannel are never replaced or paused.
import fs from 'node:fs'
import path from 'node:path'
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
const input=JSON.parse(fs.readFileSync(0,'utf8')),seed=input.paired_runtime_inputs?.seed
try{
  if(!Number.isInteger(seed)||seed<0||seed>0xffffffff)throw Error('invalid_random_input_seed')
  const filename=path.join(input.project,'browser/evaluate.mjs'),original=fs.readFileSync(filename,'utf8'),base=path.dirname(filename),
    resolver=createRequire(path.join(base,'package.json'))
  let script=original.replace(/from (['"])(\.\/[^'"]+)\1/g,(_,q,name)=>'from '+JSON.stringify(pathToFileURL(path.join(base,name)).href))
    .replace("from 'puppeteer-core'",'from '+JSON.stringify(pathToFileURL(resolver.resolve('puppeteer-core')).href))
    .replaceAll('import.meta.url',JSON.stringify(pathToFileURL(filename).href))
  const replace=(from,to)=>{if(script.split(from).length!==2)throw Error('evaluator_patch_anchor_changed');script=script.replace(from,to)}
  replace("const input=JSON.parse(fs.readFileSync(0,'utf8')), require=",'const input='+JSON.stringify(input)+', require=')
  replace("  try { if(kind==='vue'){",`  await page.evaluate(seed=>{
    let state=seed>>>0;
    Math.random=()=>{state=(state+0x6d2b79f5)>>>0;let value=state;value=Math.imul(value^(value>>>15),value|1);value^=value+Math.imul(value^(value>>>7),value|61);return ((value^(value>>>14))>>>0)/4294967296};
  },${seed});
  const clockStart=await page.evaluate(()=>Date.now());
  try { if(kind==='vue'){`)
  replace('  const result={snapshots,png:',`  const clockEnd=await page.evaluate(()=>Date.now());
  const runtime_inputs={policy:'paired_prng_native_time_stage_v86',seed:${seed},date_not_replaced:true,native_timers_and_message_channel_unchanged:true,clock_start_ms:clockStart,clock_end_ms:clockEnd,clock_frozen:false,source_code_rewritten:false};
  const result={runtime_inputs,snapshots,png:`)
  replace('comparison_policy:emptyClassPolicy(input.source,input.code,require),browser_version:',
    'comparison_runtime_inputs:{stage_only:true,production_admission:false,native_date_untouched:true,source_sha256:'+JSON.stringify(createHash('sha256').update(input.source).digest('hex'))+',target_sha256:'+JSON.stringify(createHash('sha256').update(input.code).digest('hex'))+'},comparison_policy:emptyClassPolicy(input.source,input.code,require),browser_version:')
  await import('data:text/javascript;base64,'+Buffer.from(script).toString('base64'))
}catch(error){process.stdout.write(JSON.stringify({status:'blocked',error:error.message,production_admission:false}));process.exitCode=2}
