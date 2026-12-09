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
    const drained=page.evaluate(async kind=>{
      await Promise.resolve();
      // Vue flushes in microtasks; San uses its public nextTick queue. Both
      // must publish the deadline's changes before a paused-clock snapshot.
      if(kind==='vue')await Vue.nextTick();
      else {await new Promise(resolve=>san.nextTick(resolve));await new Promise(resolve=>san.nextTick(resolve));}
    },kind);
    // Chromium also pauses MessageChannel tasks with virtual time. Give both
    // sides the same declared 1ms quiescence window, not an unrecorded wait or
    // a source-specific longer settle timeout.
    const quiet=new Promise(resolve=>clock.once('Emulation.virtualTimeBudgetExpired',resolve));
    await clock.send('Emulation.setVirtualTimePolicy',{policy:'advance',budget:1,maxVirtualTimeTaskStarvationCount:100});
    await Promise.all([quiet,drained]);
  };
  const clockStart=await page.evaluate(()=>Date.now());
  const parts=blocks(code,kind==='vue')`)
  replace('  await new Promise(r=>setTimeout(r,input.browser.settle_ms))','  await advance(input.browser.settle_ms)')
  replace('    await new Promise(r=>setTimeout(r,100))','    await advance(100)')
  replace("    if(action.type==='click')await page.click(action.selector)",`    if(action.type==='click'){
      // ElementHandle.click waits for IntersectionObserver/rAF and cannot
      // finish with a deliberately paused clock. Keep real trusted mouse
      // events while computing the same visible element centre synchronously.
      const element=await page.$(action.selector);if(!element)throw Error('click_element_missing');
      await element.evaluate(el=>el.scrollIntoView({block:'center',inline:'center',behavior:'instant'}));
      const box=await element.boundingBox();if(!box||box.width<=0||box.height<=0)throw Error('click_element_not_visible');
      await page.mouse.click(box.x+box.width/2,box.y+box.height/2);
    }`)
  replace("  const result={snapshots,png:",`  const clockEnd=await page.evaluate(()=>Date.now());
  const runtime_inputs={policy:'paired_seed_and_advancing_native_cdp_clock_stage_v69',seed:input.paired_runtime_inputs.seed,epoch_seconds:input.paired_runtime_inputs.epoch_seconds,clock_start_ms:clockStart,clock_end_ms:clockEnd,source_code_rewritten:false,native_timer_budget_advanced:true,quiescence_ms_per_observation:1,paused_between_observation_windows:true,cpu_wall_clock_busy_loops_not_proven:true};
  const result={runtime_inputs,snapshots,png:`)
  replace("comparison_policy:emptyClassPolicy(input.source,input.code,require),browser_version:",
    "comparison_runtime_inputs:{stage_only:true,production_admission:false,evaluator_sha256:"+JSON.stringify(createHash('sha256').update(original).digest('hex'))+",source_sha256:"+JSON.stringify(createHash('sha256').update(input.source).digest('hex'))+",target_sha256:"+JSON.stringify(createHash('sha256').update(input.code).digest('hex'))+"},comparison_policy:emptyClassPolicy(input.source,input.code,require),browser_version:")
  await import('data:text/javascript;base64,'+Buffer.from(script).toString('base64'))
}catch(e){process.stdout.write(JSON.stringify({status:'blocked',error:e.message,stage_only:true,production_admission:false}));process.exitCode=2}
