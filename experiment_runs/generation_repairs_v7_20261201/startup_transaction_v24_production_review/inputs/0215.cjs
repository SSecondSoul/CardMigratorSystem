// Source-owned parent and registered-child calls with explicit literal operands.
function create(){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),
    {one,safe,sourceParent,registered,declared,entries,pathOf,method,same,print,walk}=require('./source_render_call_semantics.cjs'),
    {parentOf,key}=require('./inline_identifier_recovery.cjs');
  function analyze(source,code,repair=false){
    const result={code,changes:[],findings:[],proofs:[],mapped_bindings:[],contract:'source_literal_render_member_v7'};
    try{
      const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
      if(a.errors.length||b.errors.length||!x||!y||!a.descriptor.template||!b.descriptor.template)return result;
      const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),
        sr=sourceParent(sa),tr=parentOf(ta);
      if(!safe(sr)||!safe(tr)||[sr,tr].some(o=>one(o,'mixins')||one(o,'extends')))return result;
      let sourceModuleBound=false;traverse(sa,{Program(p){sourceModuleBound=!!p.scope.getBinding('module');p.stop()}});
      if(sourceModuleBound)return result;
      let scope;traverse(ta,{Program(p){scope=p.scope;p.stop()}});
      const binding=scope.getBinding('san'),init=binding?.path.node.init;
      if(scope.getBinding('module')||scope.getBinding('require')||!binding?.constant||binding.kind!=='const'
        ||!t.isCallExpression(init)||!t.isIdentifier(init.callee,{name:'require'})||init.arguments.length!==1
        ||!t.isStringLiteral(init.arguments[0],{value:'san'}))return result;
      let modified=false,unknownRebinding=false;const rebound=new Set();
      const rebind=n=>{if(!t.isMemberExpression(n)||!t.isThisExpression(n.object))return;
        if(!n.computed&&t.isIdentifier(n.property))rebound.add(n.property.name);
        else if(n.computed&&t.isStringLiteral(n.property))rebound.add(n.property.value);
        else unknownRebinding=true;};
      traverse(ta,{AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n,{name:'san'}))modified=true},
        UpdateExpression(p){let n=p.node.argument;while(t.isMemberExpression(n))n=n.object;if(t.isIdentifier(n,{name:'san'}))modified=true}});
      traverse(ta,{AssignmentExpression(p){rebind(p.node.left)},UpdateExpression(p){rebind(p.node.argument)},
        UnaryExpression(p){if(p.node.operator==='delete')rebind(p.node.argument)}});
      if(modified)return result;
      const region=(text,offset)=>({text,offset,ast:dom.parse(text)});
      const inline=(o,base)=>{
        const value=one(o,'template')?.value;
        if(!t.isTemplateLiteral(value)||value.expressions.length||value.quasis[0].value.raw.includes('\\')
          ||value.quasis[0].value.raw!==value.quasis[0].value.cooked)return null;
        return region(value.quasis[0].value.cooked,base+value.quasis[0].start);
      };
      const pairs=[{s:sr,d:tr,a:region(a.descriptor.template.content,a.descriptor.template.loc.start.offset),
        b:region(b.descriptor.template.content,b.descriptor.template.loc.start.offset),owner:'@outer'}],visited=new Set([tr]);
      for(let i=0;i<pairs.length&&i<32;i++){
        const {s,d,owner}=pairs[i],registry=one(s,'components')?.value;if(!safe(registry))continue;
        for(const p of registry.properties){
          const tag=key(p).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),
            childSource=registered(sa,s,tag,false),childTarget=registered(ta,d,tag,true);
          if(!childSource||!childTarget||visited.has(childTarget.object))continue;
          const r=inline(childSource.object,x.loc.start.offset),q=inline(childTarget.object,y.loc.start.offset);
          if(!r||!q)continue;visited.add(childTarget.object);
          pairs.push({s:childSource.object,d:childTarget.object,a:r,b:q,owner:owner+'/'+tag});
        }
      }
      const literal=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
        ||t.isUnaryExpression(n)&&['+','-'].includes(n.operator)&&t.isNumericLiteral(n.argument);
      const kind=(n,names,aliases)=>{
        if(!t.isCallExpression(n)||n.optional||!t.isMemberExpression(n.callee)||n.callee.computed)return false;
        const name=n.callee.property.name,path=pathOf(n.callee.object);
        if(!path||!names.has(path[0])&&!aliases.includes(path[0])||n.arguments.some(v=>!literal(v)))return false;
        return ['toUpperCase','toLowerCase','trim','trimStart','trimEnd'].includes(name)&&!n.arguments.length
          ||['join','toFixed','toPrecision'].includes(name)&&n.arguments.length<=1;
      };
      const used=new Set((source+'\n'+code).match(/[A-Za-z_$][\w$]*/g)),edits=[];
      const fresh=()=>{let i=0,name;do{name='__sourceLiteralRenderMember_'+i++}while(used.has(name));used.add(name);return name};
      const reserved=new Set(['data','watch','fire','ref','attach','detach','dispose','initData','inited','attached','disposed',
        'updated','compiled','template','components','computed','dataTypes','filters','messages','el','parent','slot','constructor','prototype','__proto__']);
      function expanded(node,owner){
        const clone=t.cloneNode(node,true);
        function visit(n){
          if(!n||typeof n!=='object')return n;if(Array.isArray(n))return n.map(visit);
          if(t.isCallExpression(n)&&!n.optional&&t.isIdentifier(n.callee)&&!reserved.has(n.callee.name)
            &&!unknownRebinding&&!rebound.has(n.callee.name)&&!declared(owner,false).has(n.callee.name)
            &&!one(one(owner,'computed')?.value,n.callee.name)){
            const slot=one(owner,n.callee.name),fn=t.isObjectMethod(slot)&&slot.kind==='method'?slot:
              t.isObjectProperty(slot)&&(t.isFunctionExpression(slot.value)||t.isArrowFunctionExpression(slot.value))?slot.value:null,
              value=t.isBlockStatement(fn?.body)?fn.body.body.length===1&&t.isReturnStatement(fn.body.body[0])&&fn.body.body[0].argument:fn?.body;
            const math=t.isCallExpression(value)&&t.isMemberExpression(value.callee)&&t.isIdentifier(value.callee.object,{name:'Math'})
                &&!fn?.params.some(p=>t.isIdentifier(p,{name:'Math'})),
              refs=t.isCallExpression(value)&&t.isMemberExpression(value.callee)?(math?value.arguments:[value.callee.object,...value.arguments]):[];
            if(fn&&!fn.async&&!fn.generator&&fn.params.every(p=>t.isIdentifier(p))
              &&new Set(fn.params.map(p=>p.name)).size===fn.params.length&&fn.params.length===n.arguments.length
              &&(!math||!scope.getBinding('Math'))&&t.isCallExpression(value)&&!value.optional
              &&t.isMemberExpression(value.callee)&&!value.callee.computed&&refs.length===fn.params.length
              &&refs.every((v,i)=>t.isIdentifier(v,{name:fn.params[i].name}))){
              const copy=t.cloneNode(value,true);
              if(!math)copy.callee.object=t.cloneNode(n.arguments[0],true);
              copy.arguments=n.arguments.slice(math?0:1).map(v=>t.cloneNode(v,true));return copy;
            }
          }
          for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))n[k]=visit(v);return n;
        }
        return visit(clone);
      }
      for(const pair of pairs){
        if(!safe(pair.s)||!safe(pair.d)||[pair.s,pair.d].some(o=>one(o,'mixins')||one(o,'extends')))continue;
        const sourceNames=declared(pair.s,true),targetNames=declared(pair.d,false),additions=[];
        for(const p of one(pair.s,'computed')?.value?.properties??[])sourceNames.add(key(p));
        for(const p of one(pair.d,'computed')?.value?.properties??[])targetNames.add(key(p));
        const sourceEntries=entries(pair.a,true),targetEntries=entries(pair.b,false);
        for(const s of sourceEntries){
          if(!s.valid)continue;const expected=[];walk(s.node,n=>{if(kind(n,sourceNames,s.aliases))expected.push(n)});
          if(!expected.length)continue;
          const matches=targetEntries.filter(v=>v.valid&&v.path===s.path&&v.role===s.role&&v.scope===s.scope);
          const binding=pair.owner+s.path+'#'+s.role;
          if(matches.length!==1){result.findings.push({code:'source_render_call_not_landed',location:binding,
            message:'Source render member call has no unique same-owner target binding/scope.'});continue;}
          const q=matches[0];
          if(JSON.stringify(s.staticClass)!==JSON.stringify(q.staticClass)||JSON.stringify(s.adjacent)!==JSON.stringify(q.adjacent)
            ||!same(s.node,expanded(q.node,pair.d))){result.findings.push({code:'source_render_call_not_landed',location:binding,
              message:'Target render expression or adjacent source text conflicts with the source member call.'});continue;}
          result.mapped_bindings.push(binding);
          const calls=[];walk(q.node,n=>{if(kind(n,sourceNames,q.aliases))calls.push(n)});
          if(!calls.length)continue;
          result.findings.push({code:'source_render_call_not_landed',location:binding,
            message:'San render member calls require a source-owned helper with explicit reactive receiver and literal operands.'});
          for(const call of calls){
            const operands=[call.callee.object,...call.arguments],path=pathOf(operands[0]);
            if(!targetNames.has(path[0])&&!q.aliases.includes(path[0]))continue;
            const name=fresh(),params=operands.map((_,i)=>t.identifier('_operand'+i)),value=t.cloneNode(call,true);
            value.callee.object=t.cloneNode(params[0]);value.arguments=params.slice(1).map(v=>t.cloneNode(v));
            additions.push(t.objectMethod('method',t.identifier(name),params,t.blockStatement([t.returnStatement(value)])));
            edits.push({start:pair.b.offset+q.start+call.start,end:pair.b.offset+q.start+call.end,
              text:print(t.callExpression(t.identifier(name),operands.map(v=>t.cloneNode(v,true))))});
            result.proofs.push({binding,member:call.callee.property.name,helper:name,receiver:print(operands[0]),
              literal_arguments:call.arguments.map(print),proof:'complete_source_expression_and_same_owner_scope_literal_argument_evaluation'});
          }
        }
        if(additions.length)edits.push({start:y.loc.start.offset+pair.d.start+1,end:y.loc.start.offset+pair.d.start+1,
          text:additions.map(print).join(',')+','});
      }
      edits.sort((a,b)=>b.start-a.start);for(let i=1;i<edits.length;i++)if(edits[i].end>edits[i-1].start)throw Error('overlapping_render_member_edits');
      if(repair){for(const e of edits)result.code=result.code.slice(0,e.start)+e.text+result.code.slice(e.end);
        if(edits.length){parser.parse(parse(result.code).descriptor.script.content,{sourceType:'unambiguous'});result.changes.push('lifted_source_literal_render_member_calls_v7')}}
      return result;
    }catch(e){return {...result,code,changes:[],error:e.message}}
  }
  return {analyze};
}
module.exports=create();

