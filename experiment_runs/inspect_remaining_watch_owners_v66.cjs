'use strict';
// Read-only diagnostic: only frozen corpus inputs and derived candidates.
const fs=require('node:fs'),path=require('node:path'),{createRequire}=require('node:module');
const root=path.resolve(__dirname,'..'),engine=createRequire(path.join(root,'migration_system/engine/package.json'));
const parse=engine('@vue/compiler-sfc').parse,parser=engine('@babel/parser'),
  h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),
  {key,parentOf}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs');
const base=path.join(__dirname,'generation_repairs_v7_20261201');
const corpus=JSON.parse(fs.readFileSync(path.join(base,'before/corpus.json'),'utf8'));
for(const row of corpus){
  if(!['TaskManager','MonitoringDashboard'].includes(row.sample.id))continue;
  const sampleArg=process.argv.find(a=>a.startsWith('--sample='));
  if(sampleArg&&row.sample.id!==sampleArg.slice(9))continue;
  for(const target of [false,true]){
    if(process.argv.includes('--source-only')&&target||process.argv.includes('--target-only')&&!target)continue;
    const filename=target?path.join(base,'frontend_v65_closed_remaining_three',row.sample.id,'candidate.san'):
      path.join(__dirname,row.batch,row.sample.frozen_vue);
    const d=parse(fs.readFileSync(filename,'utf8')).descriptor,s=d.script.content,a=parser.parse(s,{sourceType:'unambiguous'}),
      o=target?parentOf(a):h.sourceParent(a),m=target?o:h.one(o,'methods')?.value,pick=n=>n?s.slice(n.start,n.end):null;
    const namesArg=process.argv.find(a=>a.startsWith('--names='));
    const names=namesArg?namesArg.slice(8).split(','):process.argv.includes('--render')?['updateStatistics','updateSettings','showNotification','initData','updateSyncInterval']:
      row.sample.id==='TaskManager'?['addComment','toggleTaskStatus','saveToLocalStorage']:
      ['acknowledgeAlert','resolveAlert','applySettings','handleSettingsChange'];
    const record={sample:row.sample.id,target,watch:pick(h.one(o,'watch')),computed:pick(h.one(o,'computed')),
      ...(process.argv.includes('--hooks')?{hooks:['data','mounted','beforeDestroy','beforeUnmount','initData','inited','attached','disposed','watchers'].map(name=>({name,code:pick(h.one(o,name))}))}:{}),
      methods:names.map(name=>({name,code:pick(h.one(m,name))})),
      children:(h.one(o,'components')?.value?.properties??[]).map(p=>{
        const tag=key(p).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),child=h.registered(a,o,tag,target)?.object;
        return {tag,watch:pick(h.one(child,'watch')),hooks:['created','mounted','beforeUnmount'].filter(n=>h.one(child,n)),
          ...(process.argv.includes('--render')&&!target&&['task-item','task-detail','real-time-chart'].includes(tag)
            ?{template:pick(h.one(child,'template')),mounted:pick(h.one(child,'mounted'))}:{})};
      })};
    console.log(JSON.stringify(record).replace(/[^\x20-\x7e]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0')));
  }
}
