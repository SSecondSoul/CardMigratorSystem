'use strict';
// Source/Target whole-method matching and mutation proposals only. Registration,
// ordinary graph ownership and committed render dependencies are separate gates.
const engine=require('node:module').createRequire(require('node:path').join(__dirname,'../migration_system/engine/package.json'));
function plan(source,code){
  const {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),
    traverse=engine('@babel/traverse').default,generate=engine('@babel/generator').default,
    h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs'),
    {normalize}=engine('./migration_pipeline/utils/source_parent_watch_semantics.cjs');
  const result={eligible:false,production_admission:false,edits:[],methods:[],reviews:[],code};
  const name='__sourceOwnedRecords_v79',ordinary=k=>typeof k==='string'&&/^[A-Za-z_$][\w$]*$/.test(k)&&!['__proto__','prototype','constructor'].includes(k);
  const own=n=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object);
  // Babel cloneNode drops byte offsets. Preserve parser offsets for proposal
  // edits; canonical comparison separately strips metadata through h.clean.
  const tree=m=>t.file(t.program([t.expressionStatement(t.objectExpression([JSON.parse(JSON.stringify(m))]))]));
  const print=n=>generate(h.clean(n),{compact:true,comments:false}).code;
  const canonical=m=>{const ast=tree(m),bindings=[];traverse(ast,{BindingIdentifier(p){const b=p.scope.getBinding(p.node.name);if(b&&!bindings.includes(b))bindings.push(b)}});
    // Two-phase names avoid capture even when a local already resembles a label.
    let prefix='__ownedCanonical_';while(print(ast).includes(prefix))prefix+='_';
    bindings.forEach((b,i)=>b.scope.rename(b.identifier.name,prefix+i));
    bindings.forEach((b,i)=>b.scope.rename(b.identifier.name,'__ownedBinding'+i));return print(ast);};
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)throw Error('ordinary_sfc_required');
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),
      src=h.sourceParent(sa),tar=parentOf(ta),methods=h.one(src,'methods')?.value,fields=h.declared(src,true);
    if(!h.safe(src)||!h.safe(tar)||!h.safe(methods)||[...fields].some(f=>!ordinary(f)))throw Error('closed_parent_options_required');
    if(x.content.includes(name)||y.content.includes(name))throw Error('fresh_runtime_binding_required');
    const targetField=n=>t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed
      &&t.isIdentifier(n.callee.property,{name:'get'})&&own(n.callee.object)&&n.callee.object.property.name==='data'
      &&n.arguments.length===1&&t.isStringLiteral(n.arguments[0])&&fields.has(n.arguments[0].value)?n.arguments[0].value:null;
    for(const sm of methods.properties){
      const label=key(sm),tm=h.one(tar,label);
      if(!t.isObjectMethod(sm)||!t.isObjectMethod(tm)||sm.kind!=='method'||tm.kind!=='method'
        ||sm.async||tm.async||sm.generator||tm.generator||sm.params.some(p=>!t.isIdentifier(p))||tm.params.some(p=>!t.isIdentifier(p)))continue;
      const sourcePushFields=new Set();h.walk(sm.body,n=>{
        if(t.isCallExpression(n)&&t.isMemberExpression(n.callee)&&!n.callee.computed&&n.callee.property.name==='push'
          &&own(n.callee.object)&&fields.has(n.callee.object.property.name))sourcePushFields.add(n.callee.object.property.name);
      });
      const normalized=normalize(tm,fields),nt=tree(normalized);
      // Source push -> model's immutable root-array assignment is an explicit
      // physically repairable representation, not a blanket alias waiver.
      traverse(nt,{AssignmentExpression(p){const n=p.node;
        if(n.operator!=='='||!own(n.left)||!sourcePushFields.has(n.left.property.name)||!p.parentPath.isExpressionStatement()
          ||!t.isArrayExpression(n.right)||!t.isSpreadElement(n.right.elements[0])
          ||print(n.right.elements[0].argument)!==print(n.left)||n.right.elements.slice(1).some(v=>!v||t.isSpreadElement(v)))return;
        p.replaceWith(t.callExpression(t.memberExpression(n.left,t.identifier('push')),n.right.elements.slice(1)));
      }});
      if(canonical(normalize(sm,fields))!==canonical(nt.program.body[0].expression.properties[0]))continue;
      const ast=tree(tm),pending=[];let root,unsupportedOwnedWrite=false;traverse(ast,{ObjectMethod(p){root=p;p.stop();}});
      const aliases=new Set();root.traverse({VariableDeclarator(p){const n=p.node;
        if(!t.isIdentifier(n.id)||p.parent.kind!=='const'||!t.isCallExpression(n.init)||!t.isMemberExpression(n.init.callee)
          ||n.init.callee.computed||n.init.callee.property.name!=='find'||!targetField(n.init.callee.object))return;
        const binding=p.scope.getBinding(n.id.name);if(binding?.constant)aliases.add(binding);
      }});
      const record=p=>t.isIdentifier(p.node)&&aliases.has(p.scope.getBinding(p.node.name));
      const call=(method,args)=>t.callExpression(t.memberExpression(t.identifier(name),t.identifier(method)),args.map(n=>t.cloneNode(n,true)));
      const save=(p,replacement,kind)=>pending.push({start:y.loc.start.offset+p.node.start,end:y.loc.start.offset+p.node.end,
        replacement:generate(replacement,{comments:false}).code,kind,method:label});
      root.traverse({AssignmentExpression(p){const n=p.node;
        if(!t.isMemberExpression(n.left))return;
        const object=p.get('left.object');if(!record(object))return;
        if(n.operator!=='='||!p.parentPath.isExpressionStatement()||n.left.computed||!ordinary(n.left.property.name)){
          unsupportedOwnedWrite=true;return;
        }
        save(p,call('set',[n.left.object,t.stringLiteral(n.left.property.name),n.right]),'owned_record_statement_set');
      },UpdateExpression(p){if(t.isMemberExpression(p.node.argument)&&record(p.get('argument.object')))unsupportedOwnedWrite=true;
      },UnaryExpression(p){if(p.node.operator==='delete'&&t.isMemberExpression(p.node.argument)&&record(p.get('argument.object')))unsupportedOwnedWrite=true;
      },CallExpression(p){const n=p.node,c=n.callee;
        if(!t.isMemberExpression(c)||c.computed)return;
        if(own(c.object)&&c.object.property.name==='data'&&c.property.name==='set'&&p.parentPath.isExpressionStatement()
          &&n.arguments.length===2&&t.isStringLiteral(n.arguments[0])&&sourcePushFields.has(n.arguments[0].value)){
          const arr=n.arguments[1];if(t.isArrayExpression(arr)&&t.isSpreadElement(arr.elements[0])
            &&targetField(arr.elements[0].argument)===n.arguments[0].value&&arr.elements.slice(1).every(v=>v&&!t.isSpreadElement(v)))
            save(p,call('push',[arr.elements[0].argument,...arr.elements.slice(1)]),'restore_source_root_push_identity');
          return;
        }
        if(!['push','splice'].includes(c.property.name)||n.arguments.some(t.isSpreadElement))return;
        const receiver=p.get('callee.object'),r=receiver.node;
        const localArray=t.isMemberExpression(r)&&!r.computed&&ordinary(r.property.name)&&record(receiver.get('object'));
        if(!localArray&&!targetField(r))return;
        save(p,call(c.property.name,[r,...n.arguments]),localArray?'owned_record_array_'+c.property.name:'owned_root_array_'+c.property.name);
      }});
      if(unsupportedOwnedWrite){result.reviews.push({method:label,reason:'owned_write_value_or_operator_contract_not_proven'});continue;}
      if(!pending.length)continue;
      pending.sort((a,b)=>b.start-a.start);
      if(pending.some((e,i)=>i&&e.end>pending[i-1].start)){result.reviews.push({method:label,reason:'overlapping_mutation_expression_not_admitted'});continue;}
      result.edits.push(...pending);result.methods.push({method:label,source_target_complete_method_match:true,
        mutation_kinds:[...new Set(pending.map(e=>e.kind))],public_method_names_unchanged:true,
        captures_and_intrinsic_binding_proven:false,
        runtime_registration_and_ordinary_graph_proven:false});
    }
    result.edits.sort((a,b)=>b.start-a.start);
    if(result.edits.some(e=>!Number.isInteger(e.start)||!Number.isInteger(e.end)
      ||e.start<y.loc.start.offset||e.end>y.loc.start.offset+y.content.length||e.start>=e.end))throw Error('mutation_edit_range_not_proven');
    let candidate=code;for(const e of result.edits)candidate=candidate.slice(0,e.start)+e.replacement+candidate.slice(e.end);
    const checked=parse(candidate);if(checked.errors.length||!checked.descriptor.script)throw Error('candidate_sfc_parse_failed');
    parser.parse(checked.descriptor.script.content,{sourceType:'unambiguous'});
    result.code=candidate;result.eligible=result.edits.length>0;return result;
  }catch(error){return {...result,eligible:false,edits:[],code,error:error.message};}
}
exports.plan=plan;
if(require.main===module){const p=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(plan(p.source,p.code)));}
