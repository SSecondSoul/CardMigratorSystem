'use strict';
// Source-owned local binding correction, not a Source-to-San compiler.
const path=require('node:path'),{createRequire}=require('node:module');
const engine=createRequire(path.join(__dirname,'../../package.json'));
function literalBindingPlan(source,code,require=engine){
  const {parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),parser=require('@babel/parser'),
    t=require('@babel/types'),generate=require('@babel/generator').default,traverse=require('@babel/traverse').default,
    h=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const result={code,edits:[],findings:[],proofs:[],reviews:[],production_admission:true};
  const print=n=>generate(n,{compact:true,comments:false}).code;
  const norm=s=>s.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase();
  const attr=(n,name)=>{const rows=n.props.filter(p=>p.type===6&&p.name===name);return rows.length===1?rows[0]:null;};
  const bind=(n,name)=>{const rows=n.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content===name&&!p.modifiers.length);return rows.length===1?rows[0]:null;};
  const elements=n=>(n.children??[]).filter(c=>c.type===1);
  const quoted=s=>'"'+s.replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;')+'"';
  const apply=(text,edits)=>{let end=text.length;for(const e of [...edits].sort((a,b)=>b.start-a.start)){
    if(e.end>end||e.start<0||e.end<e.start)throw Error('overlapping_literal_binding_edits');
    text=text.slice(0,e.start)+e.value+text.slice(e.end);end=e.start;}return text;};
  function render(descriptor,owner,parent){
    if(parent&&descriptor.template)return {text:descriptor.template.content,start:descriptor.template.loc.start.offset,end:descriptor.template.loc.end.offset,literal:false};
    const value=h.one(owner,'template')?.value,base=descriptor.script.loc.start.offset;
    if(t.isStringLiteral(value))return {text:value.value,start:base+value.start,end:base+value.end,literal:true,kind:'string'};
    if(t.isTemplateLiteral(value)&&!value.expressions.length)return {text:value.quasis[0].value.cooked,start:base+value.start,end:base+value.end,literal:true,kind:'template'};
    return null;
  }
  function context(node,vue){
    const rows=[];
    for(const p of node.props){
      const name=vue&&p.type===7?p.name:!vue&&p.type===6&&p.name.startsWith('s-')?p.name.slice(2):null;
      if(['slot','slot-scope','scope'].includes(name)||['slot-scope','scope'].includes(p.name))return null;
      if(!['for','if','else-if','elif','else'].includes(name))continue;
      let raw=vue?p.exp?.content:p.value?.content;
      const role=name==='elif'?'else-if':name;
      if(role==='for'){
        const m=/^\s*\(?\s*([A-Za-z_$][\w$]*)(?:\s*,\s*([A-Za-z_$][\w$]*))?\s*\)?\s+in\s+([\w$.]+)(?:\s+trackby\s+[\w$.]+)?\s*$/.exec(raw??'');
        if(!m||m[1]===m[2])return null;
        raw=JSON.stringify([m[1],m[2]??'',m[3]]);
      }else if(role!=='else'){if(!raw)return null;raw=print(parser.parseExpression(raw));}
      rows.push([role,raw??'']);
    }
    return JSON.stringify(rows.sort());
  }
  function staticClasses(n){const p=attr(n,'class');return (p?.value?.content??'').replace(/\{\{[^]*?\}\}/g,'').trim().split(/\s+/).filter(Boolean).sort().join(' ');}
  function literal(n){
    if(t.isNumericLiteral(n)&&Number.isFinite(n.value))return {type:'number',raw:print(n),text:String(n.value)};
    if(t.isUnaryExpression(n,{operator:'-'})&&t.isNumericLiteral(n.argument)&&Number.isFinite(n.argument.value))return {type:'number',raw:print(n),text:String(-n.argument.value)};
    if(t.isBooleanLiteral(n))return {type:'boolean',raw:print(n),text:String(n.value)};
    if(t.isNullLiteral(n))return {type:'null',raw:'null',text:'null'};
    return null;
  }
  function property(owner,name,source){
    const map=h.one(owner,source?'props':'dataTypes')?.value;
    if(source&&t.isArrayExpression(map)){
      const names=map.elements.filter(p=>t.isStringLiteral(p)&&norm(p.value)===norm(name));
      return names.length===1?{arrayDeclaration:true}:null;
    }
    if(!h.safe(map))return null;
    const p=map.properties.filter(p=>norm(key(p))===norm(name));
    return p.length===1?p[0]:null;
  }
  function declaredType(p,source){
    const n=source?(t.isObjectExpression(p?.value)?h.one(p.value,'type')?.value:p?.value):p?.value;
    if(source&&t.isIdentifier(n)&&['Number','Boolean','String'].includes(n.name))return n.name.toLowerCase();
    if(!source&&t.isMemberExpression(n)&&!n.computed&&t.isIdentifier(n.object,{name:'DataTypes'})
      &&['number','bool','string','any','array','object'].includes(n.property.name))return n.property.name==='bool'?'boolean':n.property.name;
    return null;
  }
  try{
    const a=parse(source),b=parse(code);
    if(a.errors.length||b.errors.length||!a.descriptor.script||!b.descriptor.script||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return result;
    const sa=parser.parse(a.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(b.descriptor.script.content,{sourceType:'unambiguous'}),
      root=h.sourceParent(sa),target=parentOf(ta);
    const targetScriptOffset=b.descriptor.script.loc.start.offset;
    if(!h.safe(root)||!h.safe(target)||['mixins','extends','setup'].some(k=>h.one(root,k)||h.one(target,k)))return result;
    let sanBinding,dataTypesBinding;
    traverse(ta,{Program(p){sanBinding=p.scope.getBinding('san');dataTypesBinding=p.scope.getBinding('DataTypes');p.stop();}});
    const sanInit=sanBinding?.path.node.init,typeInit=dataTypesBinding?.path.node.init;
    if(!sanBinding?.constant||sanBinding.kind!=='const'||!t.isCallExpression(sanInit)||!t.isIdentifier(sanInit.callee,{name:'require'})
      ||sanInit.arguments.length!==1||!t.isStringLiteral(sanInit.arguments[0],{value:'san'}))return result;
    const nativeDataTypes=dataTypesBinding?.constant&&dataTypesBinding.kind==='const'&&t.isMemberExpression(typeInit)
      &&!typeInit.computed&&t.isIdentifier(typeInit.object,{name:'san'})&&t.isIdentifier(typeInit.property,{name:'DataTypes'});
    const owners=[{s:root,t:target,parent:true,path:'parent'}],seen=new Set(),edits=[],typeEdits=new Map(),sourcePaths=new WeakMap();
    traverse(sa,{enter(p){sourcePaths.set(p.node,p);}});
    function colorDomain(owner,field,leaf,active=new Set()){
      const id=owner.path+':'+field+':'+leaf;
      if(active.has(id))return null;
      active=new Set([...active,id]);
      const values=new Set(),json=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
        ||t.isUnaryExpression(n)&&['-','+','!'].includes(n.operator)&&json(n.argument)
        ||t.isArrayExpression(n)&&n.elements.every(e=>e&&json(e))
        ||t.isObjectExpression(n)&&n.properties.every(p=>t.isObjectProperty(p)&&!p.computed&&key(p)!=='__proto__'&&json(p.value));
      function arrayValue(n){
        if(t.isIdentifier(n)){
          const binding=sourcePaths.get(n)?.scope.getBinding(n.name);
          if(!binding?.constant||binding.kind!=='const'||!binding.path.isVariableDeclarator()
            ||binding.referencePaths.length!==1||binding.referencePaths[0].node!==n)return false;
          n=binding.path.node.init;
        }
        if(!t.isArrayExpression(n))return false;
        for(const row of n.elements){
          if(!t.isObjectExpression(row)||!json(row))return false;
          const colors=row.properties.filter(p=>key(p)===leaf);
          if(colors.length!==1||!t.isStringLiteral(colors[0].value)||!/^#(?:[\da-f]{3}|[\da-f]{4}|[\da-f]{6}|[\da-f]{8})$/i.test(colors[0].value.value))return false;
          values.add(colors[0].value.value);
        }
        return true;
      }
      // No hidden aliases/escapes/mutating collection operations: ordinary
      // Source-internal array factories and whole-root assignments only.
      let valid=true;
      h.walk(owner.s,n=>{
        if(t.isThisExpression(n)){
          const parent=sourcePaths.get(n)?.parent;
          if(!t.isMemberExpression(parent)||parent.object!==n)valid=false;
        }
        if(!t.isMemberExpression(n)||!t.isThisExpression(n.object))return;
        const name=n.computed&&t.isStringLiteral(n.property)?n.property.value:!n.computed?n.property.name:null;
        if(name===null){valid=false;return;}
        if(['$data','$props','$parent','$root','$refs','$options'].includes(name)){valid=false;return;}
        if(name!==field)return;
        const parent=sourcePaths.get(n)?.parent;
        if(!t.isAssignmentExpression(parent,{operator:'='})||parent.left!==n||!arrayValue(parent.right))valid=false;
      });
      if(!valid)return null;
      const data=h.one(owner.s,'data'),returned=data?.body?.body?.find(p=>t.isReturnStatement(p)),initial=h.one(returned?.argument,field);
      const prop=property(owner.s,field,true);
      if(initial&&prop)return null;
      if(initial){if(!arrayValue(initial.value))return null;return [...values];}
      if(!prop||!owner.parentOwner)return null;
      const parent=owner.parentOwner,view=render(a.descriptor,parent.s,parent.parent);
      if(!view)return null;
      const errors=[],tree=dom.parse(view.text,{onError:e=>errors.push(e)});if(errors.length)return null;
      let count=0;
      function uses(node){for(const n of elements(node)){
        if(n.tag==='component'||n.props.some(p=>p.type===7&&p.name==='bind'&&!p.arg))valid=false;
        if(norm(n.tag)===owner.tag){
          count++;
          const p=n.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&norm(p.arg.content)===norm(field)&&!p.modifiers.length);
          if(p.length!==1||!p[0].exp){valid=false;continue;}
          const expr=parser.parseExpression(p[0].exp.content);
          if(!t.isIdentifier(expr)){valid=false;continue;}
          const domain=colorDomain(parent,expr.name,leaf,active);
          if(domain===null)valid=false;else domain.forEach(value=>values.add(value));
        }
        uses(n);
      }}uses(tree);
      return valid&&count?[...values]:null;
    }
    for(const owner of owners){
      if(seen.has(owner.s))continue;seen.add(owner.s);
      const registry=h.one(owner.s,'components')?.value;
      if(h.safe(registry))for(const p of registry.properties){const tag=norm(key(p)),x=h.registered(sa,owner.s,tag,false),y=h.registered(ta,owner.t,tag,true);
        if(x&&y)owners.push({s:x.object,t:y.object,parent:false,path:owner.path+'.components.'+tag,parentOwner:owner,tag});}
      const left=render(a.descriptor,owner.s,owner.parent),right=render(b.descriptor,owner.t,owner.parent);
      if(!left||!right)continue;
      const errors=[],x=dom.parse(left.text,{onError:e=>errors.push(e)}),y=dom.parse(right.text,{onError:e=>errors.push(e)}),local=[];
      if(errors.length)continue;
      function pair(a,b,location,aliases=new Map()){
        const as=elements(a),bs=elements(b);if(as.length!==bs.length)return;
        for(let i=0;i<as.length;i++){
          const s=as[i],d=bs[i],scope=context(s,true),targetScope=context(d,false),at=location.concat(i);
          if(norm(s.tag)!==norm(d.tag)||scope===null||targetScope===null||scope!==targetScope)continue;
          const localAliases=new Map(aliases),forDirective=s.props.find(p=>p.type===7&&p.name==='for');
          if(forDirective?.exp){const m=/^\s*\(?\s*([A-Za-z_$][\w$]*)(?:\s*,\s*[A-Za-z_$][\w$]*)?\s*\)?\s+in\s+([A-Za-z_$][\w$]*)\s*$/.exec(forDirective.exp.content);
            if(m)localAliases.set(m[1],m[2]);else localAliases.clear();}
          const tag=norm(s.tag),child=h.registered(sa,owner.s,tag,false),targetChild=h.registered(ta,owner.t,tag,true);
          if(nativeDataTypes&&child&&targetChild&&!s.props.some(p=>p.type===7&&p.name==='bind'&&!p.arg))for(const p of s.props){
            if(p.type!==7||p.name!=='bind'||!p.arg?.isStatic||p.modifiers.length||!p.exp||['key','ref','is','class','style'].includes(p.arg.content))continue;
            if(bind(s,p.arg.content)!==p)continue;
            const value=literal(parser.parseExpression(p.exp.content));if(!value)continue;
            const name=p.arg.content,sp=property(child.object,name,true),tp=property(targetChild.object,name,false),q=attr(d,name);
            const targetType=declaredType(tp,false);
            if(!sp||!tp||!q?.value)continue;
            if(sp.arrayDeclaration){if(!targetType)continue;}
            else if(declaredType(sp,true)!==value.type||targetType!==value.type)continue;
            const raw=q.value.content,landed=/^\s*\{\{[^]*\}\}\s*$/.test(raw)&&print(parser.parseExpression(raw.replace(/^\s*\{\{|\}\}\s*$/g,'')))===value.raw;
            if(!landed&&raw!==value.text)continue;
            const proof={family:'source_literal_component_prop',owner:owner.path,path:at,tag,prop:name,type:value.type,landed,
              registered_child_pair:true,source_literal:value.raw,arbitrary_external_prop_types_proven:false};
            result.proofs.push(proof);
            // Vue array-form props are untyped. A model-invented DataTypes
            // string/number restriction is not evidence that its literal caller
            // should be coerced. Restore the declared untyped input constraint.
            if(sp.arrayDeclaration&&targetType!=='any'&&!typeEdits.has(tp.value.start)){
              result.findings.push({code:'source_untyped_component_prop_constraint_not_landed',location:owner.path+'.components.'+tag+'.dataTypes.'+name});
              typeEdits.set(tp.value.start,{start:targetScriptOffset+tp.value.start,end:targetScriptOffset+tp.value.end,value:'DataTypes.any'});
            }
            if(!landed){result.findings.push({code:'source_literal_component_prop_type_not_landed',location:owner.path+'.template.'+at.join('.')+'@'+name});
              local.push({start:q.loc.start.offset,end:q.loc.end.offset,value:name+'='+quoted('{{'+value.raw+'}}')});}
          }
          // Color values have no Vue numeric px coercion. Exact single-property
          // Source object and Target concatenation only; never guess arbitrary CSS.
          const style=bind(s,'style'),q=attr(d,'style');
          if(style?.exp&&q?.value&&staticClasses(s)===staticClasses(d)){
            const obj=parser.parseExpression(style.exp.content);
            if(t.isObjectExpression(obj)&&obj.properties.length===1){
              const p=obj.properties[0],name=key(p),css=norm(name??'');
              if(t.isObjectProperty(p)&&!p.computed&&['color','background-color','border-color','border-top-color','border-right-color','border-bottom-color','border-left-color','outline-color'].includes(css)&&h.pathOf(p.value)){
                const raw=q.value.content,landed=/^\s*\{\{[^]*\}\}\s*$/.test(raw),broken=/^\s*\{=([^]*?)\}\s*$/.exec(raw);
                const flatten=n=>t.isBinaryExpression(n,{operator:'+'})?[...flatten(n.left),...flatten(n.right)]:[n];
                const inside=broken?.[1]??(landed?raw.replace(/^\s*\{\{|\}\}\s*$/g,''):null);
                if(inside!==null){let parts;try{parts=flatten(parser.parseExpression(inside));}catch{parts=[];}
                  if(parts.length===3&&t.isStringLiteral(parts[0])&&parts[0].value.replace(/\s/g,'')===css+':'
                    &&print(parts[1])===print(p.value)&&t.isStringLiteral(parts[2],{value:';'})){
                    const operand=h.pathOf(p.value),field=operand?.length===2?localAliases.get(operand[0]):null,
                      domain=field?colorDomain(owner,field,operand[1]):null;
                    if(domain!==null)result.proofs.push({family:'source_single_color_style',owner:owner.path,path:at,property:css,operand:print(p.value),landed,
                      source_internal_finite_hex_colors:domain,arbitrary_external_prop_values_proven:false});
                    else result.reviews.push({location:owner.path+'.template.'+at.join('.')+'@style',reason:'source_color_value_domain_unproven_invalid_css_assignment_history_may_differ'});
                    if(!landed)result.findings.push({code:'source_color_style_binding_not_landed',location:owner.path+'.template.'+at.join('.')+'@style'});
                    if(!landed&&domain!==null){
                      local.push({start:q.loc.start.offset,end:q.loc.end.offset,value:'style='+quoted('{{'+print(parser.parseExpression(inside))+'}}')});}
                  }
                }
              }
            }
          }
          pair(s,d,at,localAliases);
        }
      }
      pair(x,y,[]);
      if(local.length){const repaired=apply(right.text,local);require('san').parseTemplate(repaired);
        const value=!right.literal?repaired:right.kind==='string'?JSON.stringify(repaired):'`'+repaired.replace(/\\/g,'\\\\').replace(/`/g,'\\`').replace(/\$\{/g,'\\${').replace(/<\/script/gi,'<\\/script')+'`';
        edits.push({start:right.start,end:right.end,value});}
    }
    result.edits=[...edits,...typeEdits.values()];result.code=apply(code,result.edits);
    if(edits.length){const after=parse(result.code);if(after.errors.length)throw Error('literal_binding_repair_sfc_invalid');parser.parse(after.descriptor.script.content,{sourceType:'unambiguous'});}
    return result;
  }catch(e){return {...result,code,edits:[],error:e.message};}
}
exports.literalBindingPlan=literalBindingPlan;

exports.run=function(input){
  const {source,code}=input,result={code,changes:[],findings:[],proofs:[],reviews:[],production_admission:true};
  if(typeof source!=='string'||typeof code!=='string')return {...result,error:'invalid_source_literal_binding_input'};
  const marker=code.includes('__sourcePrimitiveRenderArtifact_v58')||code.includes('__sourcePrimitiveWatch_')||code.includes('createOwnedPrimitiveRenderQueue');
  const owned=engine('./migration_pipeline/utils/source_owned_primitive_watch.cjs');
  let projection=code;
  if(marker){const checked=owned.inspectOwnedPrimitive(source,code,engine);
    if(!checked.landed){result.reviews.push({reason:'unproven_owned_artifact_not_rewritten:'+checked.reason});return result;}
    projection=checked.projection;
  }
  const plan=literalBindingPlan(source,projection,engine);
  if(plan.error)return {...result,error:plan.error};
  const messages={
    source_literal_component_prop_type_not_landed:'Source numeric/boolean child binding was emitted as a string; preserve its typed one-way value.',
    source_untyped_component_prop_constraint_not_landed:'Source array-form props are untyped; the Target introduced a restrictive type not declared by Source.',
    source_color_style_binding_not_landed:'Source single-property color binding became malformed San interpolation; the exact Source operand must remain reactive.',
  };
  result.findings=plan.findings.map(p=>({...p,severity:'error',message:messages[p.code]}));
  result.proofs=plan.proofs.map(p=>({...p,owned_runtime_projection_proven:marker}));
  result.reviews.push(...plan.reviews);
  if(!input.repair||plan.code===projection)return result;
  if(marker){const rebuilt=owned.compileOwnedPrimitive(source,plan.code,engine);
    if(!rebuilt.eligible){result.reviews.push({reason:'owned_artifact_rebuild_declined:'+rebuilt.reason});return result;}
    const checked=owned.inspectOwnedPrimitive(source,rebuilt.code,engine);
    if(!checked.landed){result.reviews.push({reason:'rebuilt_artifact_not_verified:'+checked.reason});return result;}
    result.code=rebuilt.code;
  }else result.code=plan.code;
  result.changes.push('source_owned_literal_prop_and_color_binding_v68');
  return result;
};
if(require.main===module){try{process.stdout.write(JSON.stringify(exports.run(JSON.parse(require('node:fs').readFileSync(0,'utf8')))));}
catch(e){process.stdout.write(JSON.stringify({error:e.message}));}}
