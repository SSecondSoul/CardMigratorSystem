// Staging driver only. Reuse the existing evaluator verbatim except for
// declared, paired browser runtime inputs; never rewrite component Source/code.
import fs from 'node:fs'
import path from 'node:path'
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'
const input=JSON.parse(fs.readFileSync(0,'utf8')),policy=input.paired_runtime_inputs
try{
  if(!policy||!Number.isInteger(policy.seed)||policy.seed<0||policy.seed>0xffffffff
    ||!Number.isSafeInteger(policy.epoch_seconds)||policy.epoch_seconds<0)throw Error('invalid_paired_runtime_inputs')
  const filename=path.join(input.project,'browser/evaluate.mjs'),original=fs.readFileSync(filename,'utf8'),
    base=path.dirname(filename),resolver=createRequire(path.join(base,'package.json'))
  let script=original.replace(/from (['"])(\.\/[^'"]+)\1/g,(_,q,name)=>'from '+JSON.stringify(pathToFileURL(path.join(base,name)).href))
    .replace("from 'puppeteer-core'",'from '+JSON.stringify(pathToFileURL(resolver.resolve('puppeteer-core')).href))
    .replaceAll('import.meta.url',JSON.stringify(pathToFileURL(filename).href))
  const replace=(from,to)=>{if(script.split(from).length!==2)throw Error('evaluator_patch_anchor_changed');script=script.replace(from,to)}
  replace("const input=JSON.parse(fs.readFileSync(0,'utf8')), require=",'const input='+JSON.stringify(input)+', require=')
  replace('  await page.evaluateOnNewDocument(()=>{',`  await page.evaluateOnNewDocument(seed=>{
    let state=seed>>>0;
    Math.random=()=>{state=(state+0x6d2b79f5)>>>0;let value=state;value=Math.imul(value^(value>>>15),value|1);value^=value+Math.imul(value^(value>>>7),value|61);return ((value^(value>>>14))>>>0)/4294967296};
  },input.paired_runtime_inputs.seed);
  await page.evaluateOnNewDocument(()=>{`)
  replace("  const parts=blocks(code,kind==='vue')",`  const clock=await page.createCDPSession();
  await clock.send('Emulation.setVirtualTimePolicy',{policy:'pause',initialVirtualTime:input.paired_runtime_inputs.epoch_seconds});
  const advance=async milliseconds=>{
    const ended=new Promise(resolve=>clock.once('Emulation.virtualTimeBudgetExpired',resolve));
    await clock.send('Emulation.setVirtualTimePolicy',{policy:'advance',budget:milliseconds,maxVirtualTimeTaskStarvationCount:100});
    await ended;
    await page.evaluate(()=>Promise.resolve());
  };
  const clockStart=await page.evaluate(()=>Date.now());
  const parts=blocks(code,kind==='vue')`)
  replace('  await new Promise(r=>setTimeout(r,input.browser.settle_ms))','  await advance(input.browser.settle_ms)')
  replace('    await new Promise(r=>setTimeout(r,100))','    await advance(100)')
  replace("  const result={snapshots,png:",`  const clockEnd=await page.evaluate(()=>Date.now());
  const runtime_inputs={policy:'paired_seed_and_advancing_native_cdp_clock_stage_v69',seed:input.paired_runtime_inputs.seed,epoch_seconds:input.paired_runtime_inputs.epoch_seconds,clock_start_ms:clockStart,clock_end_ms:clockEnd,source_code_rewritten:false,virtual_time_frozen_during_observation:false};
  const result={runtime_inputs,snapshots,png:`)
  replace("comparison_policy:emptyClassPolicy(input.source,input.code,require),browser_version:",
    "comparison_runtime_inputs:{stage_only:true,production_admission:false,evaluator_sha256:"+JSON.stringify(createHash('sha256').update(original).digest('hex'))+",source_sha256:"+JSON.stringify(createHash('sha256').update(input.source).digest('hex'))+",target_sha256:"+JSON.stringify(createHash('sha256').update(input.code).digest('hex'))+"},comparison_policy:emptyClassPolicy(input.source,input.code,require),browser_version:")
  await import('data:text/javascript;base64,'+Buffer.from(script).toString('base64'))
}catch(e){process.stdout.write(JSON.stringify({status:'blocked',error:e.message,stage_only:true,production_admission:false}));process.exitCode=2}
