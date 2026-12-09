// Offline development evidence only. Does not admit production diagnostics.
// Run: node experiment_runs/v24_task_write_probe.cjs
const fs = require('fs');
const path = require('path');
const assert = require('assert/strict');
const {createRequire} = require('module');
const {spawnSync} = require('child_process');
const workspace = path.resolve(__dirname, '..');
const engine = path.join(workspace, 'migration_system/engine');
const fromEngine = createRequire(path.join(engine, 'package.json'));
const parser = fromEngine('@babel/parser');
const t = fromEngine('@babel/types');
const traverse = fromEngine('@babel/traverse').default;
const generate = fromEngine('@babel/generator').default;
const {parse} = fromEngine('@vue/compiler-sfc');
const {one, safe, declared, sourceParent, clean, walk} = fromEngine('./migration_pipeline/utils/source_render_call_semantics.cjs');
const {parentOf} = fromEngine('./migration_pipeline/utils/inline_identifier_recovery.cjs');
const {normalize, inspection} = fromEngine('./migration_pipeline/utils/source_parent_watch_semantics.cjs');
const print = node => generate(clean(node), {compact:true, comments:false}).code;
const tree = method => t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(method, true)]))]));
const own = (node, name) => t.isMemberExpression(node) && !node.computed && t.isThisExpression(node.object)
  && (!name || t.isIdentifier(node.property, {name}));
const get = node => t.isCallExpression(node) && t.isMemberExpression(node.callee) && !node.callee.computed
  && own(node.callee.object, 'data') && t.isIdentifier(node.callee.property, {name:'get'})
  && node.arguments.length === 1 && t.isStringLiteral(node.arguments[0]) ? node.arguments[0].value : null;

function methodRoot(ast) { let root; traverse(ast, {ObjectMethod(p) {root=p; p.stop();}}); return root; }
function bindings(ast) {
  const values=[];
  traverse(ast, {Scope(p) {for(const binding of Object.values(p.scope.bindings)) if(!values.includes(binding)) values.push(binding);}});
  return values.sort((a,b)=>(a.identifier.start ?? 0)-(b.identifier.start ?? 0));
}
function alpha(method,prefix='__v24_bound_') {
  const ast=tree(method), entries=bindings(ast);
  entries.forEach((binding,index)=>binding.scope.rename(binding.identifier.name, prefix+index));
  return print(methodRoot(ast).node);
}
function alignToSource(source, target) {
  const ast=tree(target), sourceBindings=bindings(tree(source)), targetBindings=bindings(ast);
  if(sourceBindings.length!==targetBindings.length) throw Error('binding count differs');
  targetBindings.forEach((binding,index)=>binding.scope.rename(binding.identifier.name, '__v24_align_'+index));
  targetBindings.forEach((binding,index)=>binding.scope.rename('__v24_align_'+index, sourceBindings[index].identifier.name));
  return methodRoot(ast).node;
}

// Narrow pre-stage: synthesize a missing local alias only after the complete
// source method projects exactly to the generated method, including bound names.
// The existing production transaction validator must then prove copy/commit.
function directTransactionAlias(vue, code) {
  const sourceSfc=parse(vue),targetSfc=parse(code);
  if(sourceSfc.errors.length||targetSfc.errors.length||sourceSfc.descriptor.scriptSetup||targetSfc.descriptor.scriptSetup
    ||!sourceSfc.descriptor.script||!targetSfc.descriptor.script)return {code,proofs:[]};
  const source=sourceSfc.descriptor.script, target=targetSfc.descriptor.script;
  const original=sourceParent(parser.parse(source.content,{sourceType:'unambiguous'}));
  const parent=parentOf(parser.parse(target.content,{sourceType:'unambiguous'}));
  if(!safe(original)||!safe(parent)||!safe(one(original,'methods')?.value))return {code,proofs:[]};
  const methods=one(original,'methods')?.value, fields=declared(original,true);
  for(const item of one(original,'computed')?.value?.properties || []) if(t.isObjectMethod(item)) fields.add(item.key.name);
  const edits=[], proofs=[];
  for(const candidate of parent.properties) {
    if(!t.isObjectMethod(candidate)) continue;
    const sourceMethod=one(methods,candidate.key.name);
    if(!t.isObjectMethod(sourceMethod)) continue;
    const normalizedTarget=normalize(candidate,fields), normalizedSource=normalize(sourceMethod,fields);
    const used=new Set();for(const node of [normalizedTarget,normalizedSource])walk(node,item=>{if(t.isIdentifier(item))used.add(item.name);});
    let prefix='__v24_bound_';while([...used].some(name=>name.startsWith(prefix)))prefix+='_';
    if(alpha(normalizedTarget,prefix)!==alpha(normalizedSource,prefix)) continue;
    const roots=[];
    walk(sourceMethod.body,node=>{
      if(t.isCallExpression(node) && t.isMemberExpression(node.callee) && !node.callee.computed
        && t.isIdentifier(node.callee.property,{name:'splice'}) && own(node.callee.object)) roots.push(node.callee.object.property.name);
    });
    if(roots.length!==2 || roots[0]!==roots[1]) continue;
    const field=roots[0], aligned=alignToSource(sourceMethod,candidate), ast=tree(aligned), root=methodRoot(ast);
    const reads=[];
    root.traverse({CallExpression(p) {if(get(p.node)===field) reads.push(p);}});
    if(!reads.length || reads.some(p=>!p.parentPath.isMemberExpression() || p.parent.computed
      || p.parent.object!==p.node || !['findIndex','splice'].includes(p.parent.property.name))) continue;
    let first=reads[0]; while(first.parentPath!==root.get('body')) first=first.parentPath;
    if(!first.isVariableDeclaration() || !first.inList) continue;
    const alias=root.scope.generateUidIdentifier('sourceTransaction_'+field);
    reads.forEach(p=>p.replaceWith(t.cloneNode(alias)));
    first.insertBefore(t.variableDeclaration('const',[t.variableDeclarator(alias,
      parser.parseExpression('this.data.get('+JSON.stringify(field)+')'))]));
    edits.push({start:target.loc.start.offset+candidate.start,end:target.loc.start.offset+candidate.end,text:print(root.node)});
    proofs.push({method:candidate.key.name,field,full_source_projection_equal:true,bound_identifiers_aligned:true,
      direct_reads:reads.length,production_transaction_validator_still_required:true});
  }
  edits.sort((a,b)=>b.start-a.start);
  for(const edit of edits) code=code.slice(0,edit.start)+edit.text+code.slice(edit.end);
  return {code,proofs};
}

function transaction(vue,code,repair) {
  const result=spawnSync(process.execPath,[path.join(engine,'migration_pipeline/utils/source_array_transaction_semantics.cjs')],
    {input:JSON.stringify({vue,code,repair}),encoding:'utf8',maxBuffer:16*1024*1024});
  if(result.status!==0) throw Error(result.stderr);
  const parsed=JSON.parse(result.stdout); if(parsed.error) throw Error(parsed.error); return parsed;
}

function repairDirectTransactions(vue,code) {
  const staged=directTransactionAlias(vue,code);
  if(!staged.proofs.length)return {code,proofs:[],changes:[]};
  const repaired=transaction(vue,staged.code,true),verified=transaction(vue,repaired.code,false);
  const proven=staged.proofs.every(item=>verified.proofs.some(proof=>proof.method===item.method&&proof.field===item.field
    &&proof.copied_before_mutation&&proof.commit_immediately_after_last_splice));
  if(!proven||verified.findings.length)return {code,proofs:[],changes:[]};
  return {code:repaired.code,proofs:staged.proofs,transactionProofs:verified.proofs,changes:['synthesized_exact_source_transaction_alias']};
}

async function main() {
  const corpus=JSON.parse(fs.readFileSync(path.join(workspace,'experiment_runs/generation_repairs_v7_20261201/before/corpus.json'),'utf8'));
  const sample=corpus.find(row=>row.sample.id==='TaskManager').sample;
  const vue=fs.readFileSync(path.join(workspace,'experiment_runs/real_system_experiment70_v6_20261130',sample.frozen_vue),'utf8');
  const code=fs.readFileSync(path.join(workspace,'experiment_runs/generation_repairs_v7_20261201/frontend_v21_remaining_three/TaskManager/candidate.san'),'utf8');
  const staged=directTransactionAlias(vue,code);
  assert.equal(staged.proofs.length,1);
  const repaired=transaction(vue,staged.code,true), verified=transaction(vue,repaired.code,false);
  assert.deepEqual(verified.findings,[]);
  assert.equal(verified.proofs[0].copied_before_mutation,true);
  assert.equal(verified.proofs[0].commit_immediately_after_last_splice,true);
  const wrongGuard=code.replace('originalIndex!==-1&&targetOriginalIndex!==-1','originalIndex!==-2&&targetOriginalIndex!==-1');
  assert.equal(directTransactionAlias(vue,wrongGuard).proofs.length,0);
  const unexpectedEffect=code.replace('targetOriginalIndex-=1','this.showNotification("intervening");targetOriginalIndex-=1');
  assert.equal(directTransactionAlias(vue,unexpectedEffect).proofs.length,0);
  const renamed=repairDirectTransactions(vue.replace(/\bmoveTask\b/g,'transferRow').replace(/\btasks\b/g,'records'),
    code.replace(/\bmoveTask\b/g,'transferRow').replace(/\btasks\b/g,'records'));
  assert.equal(renamed.proofs[0].method,'transferRow');assert.equal(renamed.proofs[0].field,'records');
  assert.equal(repairDirectTransactions(vue,unexpectedEffect).code,unexpectedEffect);
  assert.equal(repairDirectTransactions(vue,wrongGuard).code,wrongGuard);
  const originalAst=parser.parse(parse(vue).descriptor.script.content,{sourceType:'unambiguous'});
  const originalParent=sourceParent(originalAst), originalMethods=one(originalParent,'methods').value;
  const finalParent=parentOf(parser.parse(parse(repaired.code).descriptor.script.content,{sourceType:'unambiguous'}));
  const sourceMove=print(one(originalMethods,'moveTask')),targetMove=print(one(finalParent,'moveTask'));
  const emittedInited=print(inspection.callbacks(inspection.sourceSpec(originalParent),finalParent));
  const taskItemDeclaration=originalAst.program.body.flatMap(statement=>t.isVariableDeclaration(statement)?statement.declarations:[])
    .find(declaration=>t.isIdentifier(declaration.id,{name:'TaskItem'}));
  const taskItem=taskItemDeclaration.init;
  const sourceTaskItemMetadata={options:taskItem.properties.map(property=>property.key.name),
    localData:!!one(taskItem,'data'),localComputed:!!one(taskItem,'computed'),
    lifecycle:taskItem.properties.map(property=>property.key.name).filter(name=>['created','mounted','updated','beforeDestroy','beforeUnmount','unmounted','destroyed'].includes(name))};

  const fromBrowser=createRequire(path.join(workspace,'migration_system/browser/package.json'));
  const puppeteer=fromBrowser('puppeteer-core');
  const executable=['C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Google/Chrome/Application/chrome.exe'].find(item=>fs.existsSync(item));
  if(!executable) throw Error('browser executable unavailable');
  const browser=await puppeteer.launch({executablePath:executable,headless:true,args:['--disable-background-networking','--disable-extensions','--disable-sync']});
  const page=await browser.newPage();
  try {
    await page.setContent('<div id="mount"></div>');
    await page.addScriptTag({content:fs.readFileSync(path.join(workspace,'migration_system/frontend/node_modules/vue/dist/vue.global.js'),'utf8')});
    await page.addScriptTag({content:fs.readFileSync(fromEngine.resolve('san/dist/san.dev.js'),'utf8')});
    const probe=await page.evaluate(async({sourceMove,targetMove,emittedInited})=>{
      const wait=()=>new Promise(resolve=>setTimeout(resolve,20));
      const fire=(instance,parts,value)=>instance.data.fire({type:1,expr:{type:4,paths:parts.map(value=>({type:typeof value==='number'?2:1,value}))},value,option:{force:true}});
      const fixture=()=>({tasks:[{id:1,completed:false,comments:[]}],selectedTask:null,settings:{autoSave:true,syncInterval:60},log:[]});
      const result={};
      const template='<main><span>{{tasks[0].completed}}/{{selectedTask.completed}}</span><row-view s-for="row in filteredTasks trackby row.id" task="{{row}}"/><detail-view task="{{selectedTask}}"/></main>';
      const View=san.defineComponent({template:'<p><b>{{task.completed}}</b><i>{{task.comments.length}}</i></p>',initData(){return {task:{completed:false,comments:[]}}}});
      const C=san.defineComponent({template,components:{'row-view':View,'detail-view':View},initData:fixture,
        computed:{filteredTasks(){return this.data.get('tasks').filter(()=>true)}}});
      const instance=new C(); instance.data.set('selectedTask',instance.data.get('tasks')[0]); instance.attach(document.getElementById('mount'));
      await wait();
      const tasks=instance.data.get('tasks'),row=tasks[0],comments=row.comments;
      let nativeWatchCount=0,deepListenerCount=0;
      instance.watch('tasks',()=>nativeWatchCount++);
      instance.data.listen(change=>{if(change.expr?.paths?.[0]?.value==='tasks')deepListenerCount++;});
      row.completed=true;fire(instance,['tasks',0,'completed'],true);await wait();
      result.onlyArrayLeaf={text:instance.el.textContent,nativeWatchCount,deepListenerCount,
        arrayIdentity:instance.data.get('tasks')===tasks,recordIdentity:instance.data.get('tasks')[0]===row,
        selectedIdentity:instance.data.get('selectedTask')===row};
      fire(instance,['selectedTask','completed'],true);await wait();
      result.withSelectedAlias={text:instance.el.textContent,nativeWatchCount,deepListenerCount};
      row.comments.push({text:'one'});fire(instance,['tasks',0,'comments'],row.comments);fire(instance,['selectedTask','comments'],row.comments);await wait();
      result.nestedArray={text:instance.el.textContent,commentsIdentity:row.comments===comments,recordIdentity:instance.data.get('selectedTask')===row};
      instance.dispose();

      const sourceFn=Object.values((0,eval)('({'+sourceMove+'})'))[0];
      const targetFn=Object.values((0,eval)('({'+targetMove+'})'))[0];
      const moveData=()=>({tasks:[{id:1,completed:false},{id:2,completed:true},{id:3,completed:false},{id:4,completed:true}],dragStartIndex:0,filter:'all',selectedTask:null});
      const visible=state=>state.filter==='all'?state.tasks:state.tasks.filter(row=>!row.completed);
      result.moveMatrix=[];
      for(const [filter,from,to,after] of [['all',0,3,false],['all',3,0,false],['active',0,1,false],['active',1,0,false],['all',0,2,true],['all',null,2,false],['all',0,0,false],['all',99,0,false]]){
        const runs=[];
        for(const side of ['source','target']){
          const state=moveData();state.filter=filter;state.selectedTask=state.tasks[0];
          const before=state.tasks,records=before.slice(),log=[];
          const context=side==='source'?state:{data:{get:key=>key==='filteredTasks'?visible(state):state[key],set:(key,value)=>{state[key]=value;log.push('set:'+key);}}};
          if(side==='source')Object.defineProperty(state,'filteredTasks',{get:()=>visible(state)});
          context.showNotification=()=>log.push('notify:'+state.tasks.map(row=>row.id).join(','));
          (side==='source'?sourceFn:targetFn).call(context,from,to,after);
          runs.push({side,order:state.tasks.map(row=>row.id),drag:state.dragStartIndex,
            recordsRetained:records.every(record=>state.tasks.includes(record)),selectedRetained:state.selectedTask===records[0],
            rootRetained:state.tasks===before,log});
        }
        result.moveMatrix.push({filter,from,to,after,runs});
      }

      // Instrument instances only in this probe. The frozen Source TaskItem has
      // no local data or hooks; an injected id makes San remounts observable.
      result.keyedInstances={};
      for(const side of ['vue','san']){
        const host=document.createElement('div');document.body.appendChild(host);
        const mounted=[],disposed=[];let nextId=0,parent;
        if(side==='vue'){
          const Row={props:['task'],template:'<p>{{task.id}}</p>',mounted(){mounted.push({key:this.task.id,id:++nextId,instance:this});},unmounted(){disposed.push(this.task.id);}};
          const app=Vue.createApp({template:'<main><row-view v-for="row in filteredTasks" :key="row.id" :task="row"/></main>',components:{RowView:Row},data:moveData,
            computed:{filteredTasks(){return visible(this)}},methods:{moveTask:sourceFn,showNotification(){}}});
          parent=app.mount(host);const before=mounted.map(item=>({key:item.key,id:item.id}));
          parent.moveTask(0,2);await Vue.nextTick();
          result.keyedInstances.vue={before,after:mounted.map(item=>({key:item.key,id:item.id})),disposed:disposed.slice(),text:host.textContent};
          app.unmount();
        }else{
          const Row=san.defineComponent({template:'<p>{{task.id}}</p>',inited(){mounted.push({key:this.data.get('task.id'),id:++nextId,instance:this});},disposed(){disposed.push(this.data.get('task.id'));}});
          const P=san.defineComponent({template:'<main><row-view s-for="row in filteredTasks trackby row.id" task="{{row}}"/></main>',components:{'row-view':Row},initData:moveData,
            computed:{filteredTasks(){return visible({tasks:this.data.get('tasks'),filter:this.data.get('filter')})}},moveTask:targetFn,showNotification(){}});
          parent=new P();parent.attach(host);await wait();const before=mounted.map(item=>({key:item.key,id:item.id}));
          parent.moveTask(0,2);await wait();
          result.keyedInstances.san={before,after:mounted.map(item=>({key:item.key,id:item.id})),disposed:disposed.slice(),text:host.textContent};
          parent.dispose();
        }
        host.remove();
      }

      // Vue 3 key-addition triggers differ from value equality. Observe ownness,
      // undefined, inherited keys and prototype changes before claiming JSON scope.
      const state=Vue.reactive({settings:{autoSave:true,syncInterval:60}}),events=[];
      Vue.watch(()=>state.settings,()=>events.push('settings'),{deep:true});
      const apply=async(key,value)=>{const before=events.length;state.settings[key]=value;await Vue.nextTick();return {key,events:events.length-before,own:Object.hasOwn(state.settings,key),value:state.settings[key]===undefined?'[undefined]':typeof state.settings[key]};};
      result.dynamicKeys=[];
      for(const [key,value] of [['syncInterval',60],['syncInterval',30],['newKey',undefined],['newKey',undefined],['toString',undefined]])result.dynamicKeys.push(await apply(key,value));
      const before=events.length;state.settings.__proto__={inheritedFlag:1};await Vue.nextTick();
      result.prototype={events:events.length-before,own:Object.hasOwn(state.settings,'__proto__'),inherited:state.settings.inheritedFlag};

      // Source watcher failures occur in Vue's shared scheduler. The production
      // custom Promise queue must not be presumed to continue/render identically.
      const host=document.createElement('div');document.body.appendChild(host);
      const errorLog=[],unhandled=[];
      const onUnhandled=event=>{unhandled.push(String(event.reason?.message||event.reason));event.preventDefault();};
      window.addEventListener('unhandledrejection',onUnhandled);
      const app=Vue.createApp({template:'<p>{{tasks[0].completed}}</p>',data:fixture,watch:{
        tasks:{deep:true,handler(){errorLog.push('tasks:before');throw Error('storage_failure');}},
        settings:{deep:true,handler(){errorLog.push('settings');}}}});
      const vm=app.mount(host);vm.tasks[0].completed=true;vm.settings.syncInterval=30;
      let nextTickError=null;try{await Vue.nextTick();}catch(error){nextTickError=error.message;}
      await wait();result.vueFailure={effects:errorLog,text:host.textContent,nextTickError,unhandled};
      app.unmount();window.removeEventListener('unhandledrejection',onUnhandled);

      const sanErrorLog=[],sanUnhandled=[];
      const captureSan=event=>{sanUnhandled.push(String(event.reason?.message||event.reason));event.preventDefault();};
      window.addEventListener('unhandledrejection',captureSan);
      const currentInited=Object.values((0,eval)('({'+emittedInited+'})'))[0];
      const S=san.defineComponent({template:'<p>{{tasks[0].completed}}</p>',initData:fixture,inited:currentInited,
        updateStatistics(){sanErrorLog.push('tasks:before');},saveToLocalStorage(){throw Error('storage_failure');},
        updateSyncInterval(){sanErrorLog.push('settings');}});
      const sanHost=document.createElement('div');document.body.appendChild(sanHost);const s=new S();s.attach(sanHost);await wait();
      s.data.set('tasks',[{id:1,completed:true,comments:[]}]);s.data.set('settings',{autoSave:true,syncInterval:30});
      await wait();result.currentSanPromiseQueueFailure={effects:sanErrorLog,text:sanHost.textContent,unhandled:sanUnhandled};
      s.dispose();window.removeEventListener('unhandledrejection',captureSan);
      return result;
    },{sourceMove,targetMove,emittedInited});
    assert.equal(probe.onlyArrayLeaf.nativeWatchCount,0);
    assert.equal(probe.onlyArrayLeaf.deepListenerCount,1);
    assert.equal(probe.onlyArrayLeaf.arrayIdentity,true);
    assert.equal(probe.onlyArrayLeaf.recordIdentity,true);
    assert.equal(probe.onlyArrayLeaf.selectedIdentity,true);
    assert.equal(probe.nestedArray.commentsIdentity,true);
    assert.equal(probe.onlyArrayLeaf.text,'true/truefalse0false0');
    assert.equal(probe.withSelectedAlias.text,'true/truefalse0false0');
    assert.deepEqual(probe.vueFailure.effects,['tasks:before']);
    assert.equal(probe.vueFailure.nextTickError,'storage_failure');
    assert.equal(probe.vueFailure.text,'false');
    assert.equal(probe.currentSanPromiseQueueFailure.text,'true');
    for(const row of probe.moveMatrix){assert.deepEqual(row.runs[0].order,row.runs[1].order);assert.equal(row.runs[0].drag,row.runs[1].drag);
      for(const run of row.runs){assert.equal(run.recordsRetained,true);assert.equal(run.selectedRetained,true);}
      const commits=row.runs[1].log.filter(item=>item==='set:tasks').length;
      assert.ok(commits===0||commits===1);
      if(commits)assert.ok(row.runs[1].log.indexOf('set:tasks')<row.runs[1].log.indexOf('set:dragStartIndex'));
    }
    const summary={contract:'v24_task_write_development_probe',source:sample.frozen_vue,
      source_sha256:sample.vue_sha256,production_changes:false,
      missing_alias_stage:{proofs:staged.proofs,verified:verified.proofs,negative_cases_passed:2,
        renamed_method_and_root_passed:true,move_matrix_passed:probe.moveMatrix.length},
      sourceTaskItemMetadata,runtime:probe,
      admission:false,remaining_requirements:[
        'Data.fire must notify all Source-proven record aliases and inline child consumers.',
        'Same-identity deep writes require public Data.listen root-path scheduling; Component.watch is insufficient.',
        'Prove default Vue scheduler error, render, nextTick and pending watcher continuation before removing exception-policy findings.',
        'A closed literal-key UI proof may bound updateSettings; ordinary JSON permission alone does not admit arbitrary public keys.'
      ]};
    fs.writeFileSync(path.join(__dirname,'v24_task_write_probe.results.json'),JSON.stringify(summary,null,2));
    fs.writeFileSync(path.join(__dirname,'v24_task_write_move.candidate.san'),repaired.code);
    console.log(JSON.stringify(summary,null,2));
  } finally {await browser.close();}
}

module.exports={directTransactionAlias,repairDirectTransactions,alpha};
if(require.main===module)main().catch(error=>{console.error(error.stack);process.exitCode=1;});
