'use strict';
// Staging only: repair paired Source bindings, not a Source-to-San compiler.
const path=require('node:path'),{createRequire}=require('node:module');
const engine=createRequire(path.join(__dirname,'../migration_system/engine/package.json'));
function literalBindingPlan(source,code,require=engine){
  const {parse}=require('@vue/compiler-sfc'),dom=require('@vue/compiler-dom'),parser=require('@babel/parser'),
    t=require('@babel/types'),generate=require('@babel/generator').default,traverse=require('@babel/traverse').default,
    h=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const result={code,edits:[],findings:[],proofs:[],reviews:[],production_admission:false};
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
    const owners=[{s:root,t:target,parent:true,path:'parent'}],seen=new Set(),edits=[],typeEdits=new Map();
    for(const owner of owners){
      if(seen.has(owner.s))continue;seen.add(owner.s);
      const registry=h.one(owner.s,'components')?.value;
      if(h.safe(registry))for(const p of registry.properties){const tag=norm(key(p)),x=h.registered(sa,owner.s,tag,false),y=h.registered(ta,owner.t,tag,true);
        if(x&&y)owners.push({s:x.object,t:y.object,parent:false,path:owner.path+'.components.'+tag});}
      const left=render(a.descriptor,owner.s,owner.parent),right=render(b.descriptor,owner.t,owner.parent);
      if(!left||!right)continue;
      const errors=[],x=dom.parse(left.text,{onError:e=>errors.push(e)}),y=dom.parse(right.text,{onError:e=>errors.push(e)}),local=[];
      if(errors.length)continue;
      function pair(a,b,location){
        const as=elements(a),bs=elements(b);if(as.length!==bs.length)return;
        for(let i=0;i<as.length;i++){
          const s=as[i],d=bs[i],scope=context(s,true),targetScope=context(d,false),at=location.concat(i);
          if(norm(s.tag)!==norm(d.tag)||scope===null||targetScope===null||scope!==targetScope)continue;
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
                    result.proofs.push({family:'source_single_color_style',owner:owner.path,path:at,property:css,operand:print(p.value),landed});
                    if(!landed){result.findings.push({code:'source_color_style_binding_not_landed',location:owner.path+'.template.'+at.join('.')+'@style'});
                      local.push({start:q.loc.start.offset,end:q.loc.end.offset,value:'style='+quoted('{{'+print(parser.parseExpression(inside))+'}}')});}
                  }
                }
              }
            }
          }
          pair(s,d,at);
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
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(literalBindingPlan(input.source,input.code)));}
