// Staging alternative: leave the browser event loop, trusted interaction
// driver, timers and MessageChannel native. Only pair RNG and clock epoch;
// independent elapsed milliseconds and all raw differences remain evidence.
import fs from 'node:fs'
import path from 'node:path'
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
const input=JSON.parse(fs.readFileSync(0,'utf8')),policy=input.paired_runtime_inputs
try{
  if(!policy||!Number.isInteger(policy.seed)||policy.seed<0||policy.seed>0xffffffff
    ||!Number.isSafeInteger(policy.epoch_seconds)||policy.epoch_seconds<0)throw Error('invalid_seed_epoch_inputs')
  const filename=path.join(input.project,'browser/evaluate.mjs'),original=fs.readFileSync(filename,'utf8'),
    base=path.dirname(filename),resolver=createRequire(path.join(base,'package.json'))
  let script=original.replace(/from (['"])(\.\/[^'"]+)\1/g,(_,q,name)=>'from '+JSON.stringify(pathToFileURL(path.join(base,name)).href))
    .replace("from 'puppeteer-core'",'from '+JSON.stringify(pathToFileURL(resolver.resolve('puppeteer-core')).href))
    .replaceAll('import.meta.url',JSON.stringify(pathToFileURL(filename).href))
  const replace=(from,to)=>{if(script.split(from).length!==2)throw Error('evaluator_patch_anchor_changed');script=script.replace(from,to)}
  replace("const input=JSON.parse(fs.readFileSync(0,'utf8')), require=",'const input='+JSON.stringify(input)+', require=')
  replace("  try { if(kind==='vue'){",`  await page.evaluate(({seed,epoch_seconds})=>{
    let state=seed>>>0;
    Math.random=()=>{state=(state+0x6d2b79f5)>>>0;let value=state;value=Math.imul(value^(value>>>15),value|1);value^=value+Math.imul(value^(value>>>7),value|61);return ((value^(value>>>14))>>>0)/4294967296};
    const NativeDate=Date,start=performance.now(),now=()=>epoch_seconds*1000+Math.floor(performance.now()-start);
    function EpochDate(...args){if(new.target)return Reflect.construct(NativeDate,args.length?args:[now()],new.target===EpochDate?NativeDate:new.target);return new NativeDate(now()).toString()}
    Object.setPrototypeOf(EpochDate,NativeDate);EpochDate.prototype=NativeDate.prototype;
    Object.defineProperty(EpochDate,'name',{value:'Date'});EpochDate.now=now;globalThis.Date=EpochDate;
  },input.paired_runtime_inputs);
  const clockStart=await page.evaluate(()=>Date.now());
  try { if(kind==='vue'){`)
  replace('  const result={snapshots,png:',`  const clockEnd=await page.evaluate(()=>Date.now());
  const runtime_inputs={policy:'paired_seed_epoch_native_elapsed_stage_v72',seed:input.paired_runtime_inputs.seed,epoch_seconds:input.paired_runtime_inputs.epoch_seconds,clock_start_ms:clockStart,clock_end_ms:clockEnd,source_code_rewritten:false,native_timers_and_message_channel_unchanged:true,independent_elapsed_milliseconds_retained:true,clock_frozen:false,clock_reflection_or_host_clock_jump_equivalence_proven:false};
  const result={runtime_inputs,snapshots,png:`)
  replace('comparison_policy:emptyClassPolicy(input.source,input.code,require),browser_version:',
    'comparison_runtime_inputs:{stage_only:true,production_admission:false,evaluator_sha256:'+JSON.stringify(createHash('sha256').update(original).digest('hex'))+',source_sha256:'+JSON.stringify(createHash('sha256').update(input.source).digest('hex'))+',target_sha256:'+JSON.stringify(createHash('sha256').update(input.code).digest('hex'))+'},comparison_policy:emptyClassPolicy(input.source,input.code,require),browser_version:')
  await import('data:text/javascript;base64,'+Buffer.from(script).toString('base64'))
}catch(e){process.stdout.write(JSON.stringify({status:'blocked',error:e.message,stage_only:true,production_admission:false}));process.exitCode=2}
