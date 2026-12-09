// Development proposal only. Whole source method restoration for an unobserved
// ordinary array push or one selected-record mutation; no global mutation waiver.
module.exports=function(require){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,{parse}=require('@vue/compiler-sfc');
  const {one,safe,sourceParent,declared,arrayPath,walk,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object);
  const compact=n=>generate(clean(n),{compact:true,comments:false}).code;
  const method=(o,n)=>{const m=one(o,n);return t.isObjectMethod(m)&&m.kind==='method'&&!m.async&&!m.generator
    &&m.params.every(t.isIdentifier)&&!m.body.directives?.length?m:null;};
  const reject=['components','mixins','extends','watch','watchers','setup','errorCaptured'];
  const dataGet=n=>t.callExpression(parser.parseExpression('this.data.get'),[t.stringLiteral(n)]);
  const commit=(field)=>t.expressionStatement(t.callExpression(parser.parseExpression('this.data.set'),
    [t.stringLiteral(field),dataGet(field),t.objectExpression([t.objectProperty(t.identifier('force'),t.booleanLiteral(true))])]));
  const recordCommit=(field,assignment)=>{
    const row=assignment.left.object,property=assignment.left.property.name;
    const index=t.callExpression(t.memberExpression(dataGet(field),t.identifier('indexOf')),[t.cloneNode(row)]);
    const path=t.binaryExpression('+',t.binaryExpression('+',t.stringLiteral(field+'['),index),t.stringLiteral('].'+property));
    return t.expressionStatement(t.callExpression(parser.parseExpression('this.data.set'),[
      path,t.cloneNode(assignment.left,true),t.objectExpression([t.objectProperty(t.identifier('force'),t.booleanLiteral(true))])]));
  };
  function run(input){
    const result={code:input.code,changes:[],proofs:[],reviews:[],production_admission:false};
    try{
      const a=parse(input.vue),b=parse(input.code);
      if(a.errors.length||b.errors.length||!a.descriptor.script||!b.descriptor.script||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return result;
      const sourceAst=parser.parse(a.descriptor.script.content,{sourceType:'unambiguous'}),targetAst=parser.parse(b.descriptor.script.content,{sourceType:'unambiguous'}),
        root=sourceParent(sourceAst),target=parentOf(targetAst),methods=one(root,'methods')?.value;
      if(!safe(root)||!safe(target)||!safe(methods)||reject.some(k=>one(root,k)||one(target,k))||one(target,'methods'))return result;
      if(['data','watch','fire'].some(k=>one(methods,k)||one(target,k)))return result;
      let native=true;
      for(const ast of [sourceAst,targetAst])traverse(ast,{
        Scope(p){if(['Object','Array','Number','Math','Promise','Reflect'].some(n=>p.scope.hasOwnBinding(n)))native=false;},
        ThisExpression(p){if(!p.parentPath.isMemberExpression()||p.parent.object!==p.node||p.parent.computed)native=false;},
        MemberExpression(p){const n=p.node;if(own(n)&&['watch','$watch','$refs','$el','$data'].includes(n.property.name))native=false;
          if(!n.computed&&['__proto__','prototype','constructor'].includes(n.property.name))native=false;},
        AssignmentExpression(p){let n=p.node.left;while(t.isMemberExpression(n))n=n.object;
          if(t.isIdentifier(n)&&['Object','Array','Math','Number','globalThis','window'].includes(n.name))native=false;}
      });
      let san;traverse(targetAst,{Program(p){san=p.scope.getBinding('san');p.stop();}});
      if(!native||!san?.constant||san.kind!=='const'||!t.isCallExpression(san.path.node.init)
        ||!t.isIdentifier(san.path.node.init.callee,{name:'require'})||san.path.node.init.arguments.length!==1
        ||!t.isStringLiteral(san.path.node.init.arguments[0],{value:'san'}))return result;
      const fields=declared(root,true),data=method(root,'data'),values=data?.body.body.length===1&&data.body.body[0].argument;
      if(!safe(values))return result;
      const arrays=new Set([...fields].filter(f=>arrayPath(root,[f])||(()=>{
        const n=one(values,f)?.value;
        return t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed&&own(n.callee.object)
          &&n.callee.property.name==='map'&&arrayPath(root,[n.callee.object.property.name]);
      })()));
      const numeric=new Set(values.properties.filter(p=>t.isNumericLiteral(p.value)).map(key));
      function scalarUpdate(n){
        if(!own(n.argument)||!numeric.has(n.argument.property.name)||!['++','--'].includes(n.operator))throw Error('numeric_update_unproven');
        const local=t.identifier('__sourceNumericValue_v11'),old=t.identifier('__sourceNumericResult_v11'),name=n.argument.property.name;
        return t.callExpression(t.arrowFunctionExpression([],t.blockStatement([
          t.variableDeclaration('let',[t.variableDeclarator(local,dataGet(name))]),
          t.variableDeclaration('const',[t.variableDeclarator(old,t.updateExpression(n.operator,t.cloneNode(local),n.prefix))]),
          t.expressionStatement(t.callExpression(parser.parseExpression('this.data.set'),[t.stringLiteral(name),t.cloneNode(local)])),
          t.returnStatement(old)])),[]);
      }
      function lower(n,parent=null){
        if(Array.isArray(n))return n.map(v=>lower(v,parent));if(!n||typeof n!=='object')return n;
        if(t.isFunction(n)&&!t.isArrowFunctionExpression(n))throw Error('nested_receiver_unproven');
        if(t.isUpdateExpression(n)&&own(n.argument))return scalarUpdate(n);
        if(t.isAssignmentExpression(n)&&own(n.left)){
          if(n.operator!=='='||!fields.has(n.left.property.name))throw Error('state_assignment_unproven');
          return t.callExpression(parser.parseExpression('this.data.set'),[t.stringLiteral(n.left.property.name),lower(n.right,n)]);
        }
        if(t.isCallExpression(n)&&own(n.callee)){
          const name=n.callee.property.name;
          if(n.optional||n.arguments.some(t.isSpreadElement))throw Error('source_call_unproven');
          if(name==='$emit'){
            if(n.arguments.length!==2||!t.isStringLiteral(n.arguments[0]))throw Error('source_emit_unproven');
            return t.callExpression(parser.parseExpression('this.fire'),n.arguments.map(v=>lower(v,n)));
          }
          if(!method(methods,name))throw Error('source_method_dependency_unproven');
          return {...n,arguments:n.arguments.map(v=>lower(v,n))};
        }
        if(own(n)){
          if(!fields.has(n.property.name))throw Error('source_state_read_unproven');
          return dataGet(n.property.name);
        }
        if(t.isThisExpression(n))throw Error('instance_escape_unproven');
        const out={...n};for(const [k,v]of Object.entries(n))if(v&&typeof v==='object'&&!['loc','extra','comments'].includes(k))out[k]=lower(v,n);
        return out;
      }
      const edits=[];
      function closed(fn){let valid=true;traverse(sourceAst,{ReferencedIdentifier(p){
        if(p.node.start<fn.start||p.node.end>fn.end)return;
        const b=p.scope.getBinding(p.node.name);
        if(b?(b.path.node.start<fn.start||b.path.node.end>fn.end):!['Object','Array','Number','Math','undefined','NaN','Infinity'].includes(p.node.name))valid=false;
      }});return valid;}
      for(const source of methods.properties){
        const name=key(source),destination=method(target,name);if(!method(methods,name)||!destination||compact(t.arrayExpression(source.params))!==compact(t.arrayExpression(destination.params)))continue;
        try{
          if(!closed(source))throw Error('source_capture_unproven');
          const aliases=new Map(),mutations=[],dependencies=new Set();
          for(const s of source.body.body)if(t.isVariableDeclaration(s,{kind:'const'})&&s.declarations.length===1){
            const d=s.declarations[0],n=d.init;
            if(t.isIdentifier(d.id)&&t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed
              &&t.isIdentifier(n.callee.property,{name:'find'})&&own(n.callee.object)&&arrays.has(n.callee.object.property.name)){
              const predicate=n.arguments[0];
              if(n.arguments.length!==1||!t.isArrowFunctionExpression(predicate)||predicate.async||predicate.params.length!==1
                ||!t.isIdentifier(predicate.params[0])||!t.isBinaryExpression(predicate.body,{operator:'==='})
                ||!t.isMemberExpression(predicate.body.left)||predicate.body.left.computed
                ||!t.isIdentifier(predicate.body.left.object,{name:predicate.params[0].name})
                ||!t.isIdentifier(predicate.body.right)||!source.params.some(p=>p.name===predicate.body.right.name))throw Error('record_lookup_predicate_unproven');
              aliases.set(d.id.name,n.callee.object.property.name);
            }
          }
          for(const s of source.body.body){
            const n=t.isExpressionStatement(s)&&s.expression;
            if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed&&t.isIdentifier(n.callee.property,{name:'push'})
              &&own(n.callee.object)&&arrays.has(n.callee.object.property.name))mutations.push({statement:s,field:n.callee.object.property.name});
            if(t.isAssignmentExpression(n,{operator:'='})&&t.isMemberExpression(n.left)&&!n.left.computed
              &&t.isIdentifier(n.left.object)&&aliases.has(n.left.object.name))mutations.push({statement:s,field:aliases.get(n.left.object.name)});
          }
          if(mutations.length!==1)continue;
          walk(source.body,n=>{if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed&&own(n.callee.object)
            &&arrays.has(n.callee.object.property.name)&&['push','pop','shift','unshift','splice','sort','reverse','fill','copyWithin'].includes(n.callee.property.name)
            &&n!==mutations[0].statement.expression)throw Error('additional_array_mutation_unproven');});
          walk(source.body,n=>{if(t.isCallExpression(n)&&own(n.callee)&&n.callee.property.name!=='$emit')dependencies.add(n.callee.property.name);});
          for(const dependency of dependencies){const s=method(methods,dependency),d=method(target,dependency);
            if(!s||!d||!closed(s)||compact(t.arrayExpression(s.params))!==compact(t.arrayExpression(d.params))||compact(lower(s.body))!==compact(d.body))throw Error('complete_dependency_not_matched');
            walk(s.body,n=>{
              if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)||t.isNewExpression(n)||t.isUnaryExpression(n,{operator:'delete'}))throw Error('source_dependency_mutation_unproven');
              if(t.isCallExpression(n)){
                const c=n.callee;
                if(own(c)&&c.property.name==='$emit')return;
                if(t.isMemberExpression(c)&&!c.computed&&(['map','filter'].includes(c.property.name)
                  ||t.isIdentifier(c.object,{name:'Object'})&&c.property.name==='assign'&&t.isObjectExpression(n.arguments[0])&&!n.arguments[0].properties.length))return;
                throw Error('source_dependency_call_unproven');
              }
            });
          }
          const clone=t.cloneNode(source,true),body=[];
          for(const statement of source.body.body){body.push(lower(statement));
            if(statement===mutations[0].statement)body.push(t.isAssignmentExpression(statement.expression)
              ?recordCommit(mutations[0].field,statement.expression):commit(mutations[0].field));}
          clone.body=t.blockStatement(body);
          const text=compact(clone),landed=compact(destination)===text;
          result.proofs.push({method:name,field:mutations[0].field,landed,
            scope:'proposal_only_source_internal_ordinary_array_without_source_observers',
            full_source_body_preserved:true,commit_before_following_source_effects:true,
            array_and_record_identity_preserved:true,arbitrary_external_observers_proven:false});
          if(!landed&&input.repair)edits.push({start:b.descriptor.script.loc.start.offset+destination.start,
            end:b.descriptor.script.loc.start.offset+destination.end,text});
        }catch(e){result.reviews.push({method:name,reason:e.message});}
      }
      for(const e of edits.sort((a,b)=>b.start-a.start))result.code=result.code.slice(0,e.start)+e.text+result.code.slice(e.end);
      if(edits.length){parser.parse(parse(result.code).descriptor.script.content,{sourceType:'unambiguous'});result.changes=['staged_source_owned_live_array_method_v11'];}
    }catch(e){result.reviews.push({reason:e.message});}
    return result;
  }
  return {run};
};
