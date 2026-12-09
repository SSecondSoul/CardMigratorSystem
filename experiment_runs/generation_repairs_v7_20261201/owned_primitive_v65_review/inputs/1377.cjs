'use strict';
const {createRequire}=require('node:module'),path=require('node:path');
const engineRequire=createRequire(path.join(__dirname,'../../package.json'));
// Caller-only repair: restore Source sequential waits, not Promise.all.
function sequentialAsyncPlan(source,code,require=engineRequire){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    traverse=require('@babel/traverse').default,generate=require('@babel/generator').default,
    {one,safe,sourceParent,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs')
  const none={edits:[],proofs:[],production_admission:true}
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&(!name||n.property.name===name)
  const method=n=>t.isObjectMethod(n)&&n.kind==='method'&&!n.generator&&n.params.every(t.isIdentifier)
  const print=n=>Array.isArray(n)?JSON.stringify(n.map(print)):generate(clean(n),{compact:true,comments:false}).code
  const equal=(a,b)=>print(a)===print(b)
  const walk=(n,fn)=>{if(!n||typeof n!=='object')return;if(Array.isArray(n)){n.forEach(x=>walk(x,fn));return}fn(n);for(const k of t.VISITOR_KEYS[n.type]??[])walk(n[k],fn)}
  try{
    const a=parse(source),b=parse(code),s=a.descriptor,d=b.descriptor
    if(a.errors.length||b.errors.length||!s.script||!d.script||s.scriptSetup||d.scriptSetup)return none
    const sa=parser.parse(s.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.script.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta),methods=one(sr,'methods')?.value
    if(!safe(sr)||!safe(tr)||!safe(methods)||['mixins','extends'].some(k=>one(sr,k)||one(tr,k))||one(tr,'data')||one(tr,'fire'))return none
    const factory=one(sr,'data'),initial=method(factory)&&factory.body.body.length===1&&t.isReturnStatement(factory.body.body[0])&&factory.body.body[0].argument
    if(!safe(initial)||initial.properties.some(p=>!t.isObjectProperty(p)||p.computed))return none
    const fields=new Set(initial.properties.map(key))
    if([...fields].some(k=>!k||['data','watch','fire','__proto__','constructor','prototype'].includes(k)))return none
    let native=true,binding
    for(const ast of [sa,ta])traverse(ast,{
      Scope(p){if(['Promise','setTimeout','Reflect','Object'].some(n=>p.scope.hasOwnBinding(n)))native=false},
      AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object
        if(t.isIdentifier(n)&&['Promise','setTimeout','san'].includes(n.name))native=false},
      CallExpression(p){if(t.isIdentifier(p.node.callee)&&['eval','Function'].includes(p.node.callee.name))native=false}
    })
    traverse(ta,{Program(p){binding=p.scope.getBinding('san');if(p.scope.getBinding('require')||p.scope.getBinding('module'))native=false}})
    const runtime=binding?.path.node.init
    if(!native||!binding?.constant||binding.kind!=='const'||!t.isCallExpression(runtime)||!t.isIdentifier(runtime.callee,{name:'require'})
      ||runtime.arguments.length!==1||!t.isStringLiteral(runtime.arguments[0],{value:'san'}))return none
    const normalize=method=>{
      const file=t.file(t.program([t.expressionStatement(t.objectExpression([t.cloneNode(method,true)]))]))
      traverse(file,{
        UnaryExpression(p){if(p.node.operator==='!'&&t.isNumericLiteral(p.node.argument))p.replaceWith(t.booleanLiteral(!p.node.argument.value))},
        CallExpression(p){const n=p.node
          if(!t.isMemberExpression(n.callee)||n.callee.computed||!own(n.callee.object,'data'))return
          const [arg,value]=n.arguments
          if(!t.isStringLiteral(arg)||!fields.has(arg.value))throw Error('unknown_data_path')
          const member=t.memberExpression(t.thisExpression(),t.identifier(arg.value))
          if(n.callee.property.name==='get'&&n.arguments.length===1)p.replaceWith(member)
          else if(n.callee.property.name==='set'&&n.arguments.length===2&&p.parentPath.isExpressionStatement())p.replaceWith(t.assignmentExpression('=',member,value))
          else throw Error('unknown_data_operation')
        },
        MemberExpression(p){if(own(p.node,'fire')){
          if(!p.parentPath.isCallExpression()||p.key!=='callee'||p.parent.arguments.length!==2)throw Error('event_api_escape')
          p.node.property=t.identifier('$emit')
        }}
      })
      return file.program.body[0].expression.properties[0]
    }
    const edits=[],proofs=[]
    for(const src of methods.properties){try{
      const dst=one(tr,key(src))
      if(!method(src)||!src.async||!method(dst)||!equal(src.params,dst.params))continue
      const sourceTry=src.body.body.at(-1)
      if(!t.isTryStatement(sourceTry))continue
      const waits=sourceTry.block.body.map((st,i)=>t.isExpressionStatement(st)&&t.isAwaitExpression(st.expression)?i:-1).filter(i=>i>=0)
      if(!waits.length||waits.length>8)continue
      if(waits.some(i=>{const call=sourceTry.block.body[i].expression.argument
        return !t.isCallExpression(call)||call.optional||!own(call.callee)||!method(one(methods,call.callee.property.name))||!method(one(tr,call.callee.property.name))}))continue
      let attempt,prefix=dst.body.body.slice(0,-1),kind='already_async_caller'
      if(dst.async&&t.isTryStatement(dst.body.body.at(-1)))attempt=t.cloneNode(dst.body.body.at(-1),true)
      else{
        const last=dst.body.body.at(-1),promise=t.isReturnStatement(last)&&last.argument
        if(dst.async||!t.isNewExpression(promise)||!t.isIdentifier(promise.callee,{name:'Promise'})||promise.arguments.length!==1)continue
        const executor=promise.arguments[0]
        if(!t.isArrowFunctionExpression(executor)||executor.async||executor.params.length!==1||!t.isIdentifier(executor.params[0])
          ||!t.isBlockStatement(executor.body)||executor.body.body.length!==1)continue
        const timer=executor.body.body[0].expression
        if(!t.isCallExpression(timer)||!t.isIdentifier(timer.callee,{name:'setTimeout'})||timer.arguments.length!==2||!t.isNumericLiteral(timer.arguments[1],{value:0}))continue
        const callback=timer.arguments[0]
        if(!t.isArrowFunctionExpression(callback)||callback.async||callback.params.length||!t.isBlockStatement(callback.body)
          ||callback.body.body.length!==1||!t.isTryStatement(callback.body.body[0]))continue
        attempt=t.cloneNode(callback.body.body[0],true)
        const complete=attempt.finalizer?.body.at(-1)?.expression
        if(!t.isCallExpression(complete)||!t.isIdentifier(complete.callee,{name:executor.params[0].name})||complete.arguments.length)continue
        let references=0,escaped=false
        walk(executor.body,n=>{if(t.isIdentifier(n,{name:executor.params[0].name}))references++
          if(t.isFunction(n)&&n!==callback&&!t.isArrowFunctionExpression(n))escaped=true})
        if(references!==1||escaped)continue
        attempt.finalizer.body.pop()
        if(!sourceTry.finalizer&&!attempt.finalizer.body.length)attempt.finalizer=null
        kind='zero_delay_wrapper'
      }
      let changed=false,valid=attempt.block.body.length===sourceTry.block.body.length
      for(const i of waits){
        const existing=attempt.block.body[i],expected=sourceTry.block.body[i].expression.argument
        if(!t.isExpressionStatement(existing)){valid=false;break}
        if(t.isAwaitExpression(existing.expression))continue
        const projected=normalize(t.objectMethod('method',t.identifier('compare'),[],t.blockStatement([existing]))).body.body[0].expression
        if(!equal(projected,expected)){valid=false;break}
        existing.expression=t.awaitExpression(existing.expression);changed=true
      }
      if(!valid||!changed)continue
      const fixed=t.cloneNode(dst,true);fixed.async=true;fixed.body.body=[...prefix,attempt]
      if(!equal(normalize(fixed),src))continue
      edits.push({start:d.script.loc.start.offset+dst.start,end:d.script.loc.start.offset+dst.end,
        replacement:generate(fixed,{comments:false}).code,rule:'source_matched_sequential_async_wait_v44',method:key(src)})
      proofs.push({method:key(src),wait_count:waits.length,source_order_preserved:true,wrapper:kind,
        complete_caller_body_matched:true,callee_implementations_proven:false,framework_error_policy_equivalence_proven:false})
    }catch{/* Keep independent caller proofs when another method is unsupported. */}}
    return {edits,proofs,production_admission:true}
  }catch{return none}
}


function analyze(input){
  const plan=sequentialAsyncPlan(input.vue||'',input.code);
  let code=input.code;
  if(input.repair)for(const e of [...plan.edits].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);
  return {...plan,code,findings:plan.edits.map(e=>({code:'source_async_sequential_wait_not_landed',
    location:'script.parent.'+e.method+'/async-sequence',
    message:'Source awaits child operations sequentially before subsequent effects and catch/finally; the complete matched Target caller launches them without waiting.'})),
    changes:input.repair&&plan.edits.length?['source_matched_sequential_async_wait_v44']:[]};
}
module.exports={sequentialAsyncPlan,analyze};
if(require.main===module){const fs=require('fs');process.stdout.write(JSON.stringify(analyze(JSON.parse(fs.readFileSync(0,'utf8')))));}
