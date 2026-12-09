'use strict';
// Exact native v-model/Target two-way path pairing. This authorizes only those
// owned write paths; number/select/checkbox VALUE semantics remain a separate
// gate. No broad root whitelist and no user-supplied component configuration.
const path=require('node:path'),crypto=require('node:crypto'),engine=require('node:module').createRequire(path.join(__dirname,'../../../../package.json')),
  {parse}=engine('@vue/compiler-sfc'),parser=engine('@babel/parser'),t=engine('@babel/types'),dom=engine('@vue/compiler-dom'),san=engine('san'),
  h=engine('./migration_pipeline/utils/source_render_call_semantics.cjs'),{key,parentOf}=engine('./migration_pipeline/utils/inline_identifier_recovery.cjs');
function compile(source,code){
  const result={eligible:false,production_admission:false,owners:[],value_semantics_proven:false,
    source_or_target_rewritten:false,arbitrary_nested_writes_authorized:false};
  try{
    const s=parse(source),d=parse(code);
    if(s.errors.length||d.errors.length||!s.descriptor.script||!d.descriptor.script)throw Error('source_model_ordinary_sfc_pair_required');
    const sa=parser.parse(s.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(d.descriptor.script.content,{sourceType:'unambiguous'}),
      queue=[{source:h.sourceParent(sa),target:parentOf(ta),path:'parent',parent:null,tag:null}];
    function parts(text){
      const node=parser.parseExpression(text),path=[];let current=node;
      while(t.isMemberExpression(current)&&!current.optional){
        if(current.computed&&!t.isStringLiteral(current.property)&&!t.isNumericLiteral(current.property))throw Error('source_model_dynamic_path_unproven');
        path.unshift(current.computed?String(current.property.value):current.property.name);current=current.object;
      }
      if(!t.isIdentifier(current))throw Error('source_model_plain_owned_accessor_required');path.unshift(current.name);
      if(path.some(key=>['__proto__','constructor','prototype'].includes(key)))throw Error('source_model_reflective_path_unproven');return path;
    }
    function template(owner,sourceSide){const value=h.one(sourceSide?owner.source:owner.target,'template')?.value;
      if(value){if(t.isStringLiteral(value))return value.value;if(t.isTemplateLiteral(value)&&!value.expressions.length)return value.quasis[0].value.cooked;throw Error('source_model_literal_template_required');}
      if(owner.path!=='parent')throw Error('source_model_child_template_missing');return (sourceSide?s:d).descriptor.template.content;
    }
    function ordinaryPath(node){const path=[];let current=node;
      while(t.isMemberExpression(current)&&!current.computed){path.unshift(current.property.name);current=current.object;}
      if(t.isIdentifier(current)){path.unshift(current.name);return path;}
      return t.isThisExpression(current)?path:null;
    }
    // An explicit DECLARED DEFAULT witness, not a proof for arbitrary external
    // props or polluted persisted settings. All resulting value semantics stay
    // unadmitted. Follow registered prop links, never a component-name table.
    function defaultValue(owner,path,seen=new Set()){
      if(!path.length)return null;
      const token=owner.path+':'+JSON.stringify(path);if(seen.has(token))return null;
      const next=new Set(seen);next.add(token);
      const data=h.one(owner.source,'data')?.body?.body?.[0]?.argument,field=h.one(data,path[0]);
      function project(value,remaining){
        if(!remaining.length)return value;
        if(t.isMemberExpression(value)||t.isIdentifier(value)){
          const route=ordinaryPath(value);return route&&defaultValue(owner,[...route,...remaining],next);
        }
        if(!t.isObjectExpression(value))return null;
        const property=remaining[0];
        for(let i=value.properties.length-1;i>=0;i--){const item=value.properties[i];
          if(t.isSpreadElement(item)){const found=project(item.argument,remaining);if(found)return found;}
          else if(key(item)===property)return project(item.value,remaining.slice(1));
        }
        return null;
      }
      if(field)return project(field.value,path.slice(1));
      const props=h.one(owner.source,'props')?.value,prop=h.one(props,path[0]),definition=prop?.value;
      if(!prop&&!(t.isArrayExpression(props)&&props.elements.some(item=>t.isStringLiteral(item,{value:path[0]}))))return null;
      const declared=h.one(definition,'default');
      if(t.isObjectProperty(declared))return project(declared.value,path.slice(1));
      if(t.isObjectMethod(declared)&&declared.body.body.length===1&&t.isReturnStatement(declared.body.body[0]))return project(declared.body.body[0].argument,path.slice(1));
      if(!owner.parent)return null;
      const values=[];
      function visit(node){if(node.type===1&&node.tag===owner.tag){
        const binding=node.props.find(item=>item.type===7&&item.name==='bind'&&item.arg?.isStatic&&item.arg.content===path[0]);
        if(!binding?.exp){values.push(null);return;}
        const route=ordinaryPath(parser.parseExpression(binding.exp.content));values.push(route&&defaultValue(owner.parent,[...route,...path.slice(1)],next));
      }for(const child of node.children??[])visit(child)}
      visit(dom.parse(template(owner.parent,true)));
      return values.length&&values.every(value=>t.isBooleanLiteral(value))?values[0]:null;
    }
    for(const owner of queue){
      const owned=new Set((h.one(owner.source,'data')?.body?.body?.[0]?.argument?.properties??[]).map(key)),bindings=[],targets=[],
        row={path:owner.path,eligible:false,nested_paths:[],numeric_paths:[],native_select_values:[],bindings:[],template_repairs:[],value_semantics_proven:false};result.owners.push(row);
      // A one-way native select sets its DOM property after options attach.
      // Match Source/Target owner, native topology, binding path and complete
      // literal option inventory. No component-name table or inferred values.
      const nativeSource=dom.parse(template(owner,true)),nativeTarget=dom.parse(template(owner,false));
      const elements=node=>(node.children??[]).filter(child=>child.type===1);
      const literalOptions=node=>{
        if(node.props.some(p=>p.type===6&&p.name==='multiple'||p.type===7&&p.name==='bind'&&p.arg?.content==='multiple'))return null;
        const children=elements(node);
        if(!children.length||children.some(child=>child.tag!=='option'||child.props.some(p=>p.type===7||/^(s-|on-)/.test(p.name))))return null;
        const values=[];
        for(const child of children){const attrs=child.props.filter(p=>p.type===6&&p.name==='value');
          if(attrs.length!==1||typeof attrs[0].value?.content!=='string'||attrs[0].value.content.includes('{{'))return null;
          values.push(attrs[0].value.content);
        }
        return values;
      };
      function selectPairs(left,right,stable=true){
        const a=elements(left),b=elements(right);
        if(a.length!==b.length)return;
        for(let index=0;index<a.length;index++){
          const s=a[index],d=b[index];if(s.tag!==d.tag)continue;
          const scope=stable&&!s.props.some(p=>p.type===7&&['for','slot'].includes(p.name)
            ||p.type===7&&p.name==='bind'&&(!p.arg||!p.arg.isStatic));
          if(scope&&s.tag==='select'&&s.ns===0&&!s.props.some(p=>p.type===7&&p.name==='model')){
            const bindings=s.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content==='value'),
              value=d.props.filter(p=>p.type===6&&p.name==='value'),expected=literalOptions(s),actual=literalOptions(d);
            if(bindings.length===1&&!bindings[0].modifiers.length&&value.length===1&&expected
              &&JSON.stringify(expected)===JSON.stringify(actual)){
              const route=parts(bindings[0].exp.content),text=value[0].value?.content.trim(),
                expr=text?.startsWith('{{')&&text.endsWith('}}')?parts(text.slice(2,-2)):null,
                declared=h.declared(owner.source,true);
              if(declared.has(route[0])&&JSON.stringify(route)===JSON.stringify(expr))
                row.native_select_values.push({path:route,option_values:expected});
            }
          }
          selectPairs(s,d,scope);
        }
      }
      selectPairs(nativeSource,nativeTarget);
      function visitSource(node){if(node.type===1){
        const model=node.props.find(prop=>prop.type===7&&prop.name==='model');
        if(model){
          if(!['input','textarea','select'].includes(node.tag)||!model.exp||model.arg||model.modifiers.length)throw Error('source_model_native_unmodified_binding_required');
          const path=parts(model.exp.content);
          if(!owned.has(path[0]))throw Error('source_model_owned_root_required');
          const type=node.props.find(prop=>prop.type===6&&prop.name==='type')?.value?.content??'text';
          if(node.props.some(prop=>prop.type===7&&prop.name==='bind'&&prop.arg?.content==='type'))throw Error('source_model_dynamic_input_type_unproven');
          if(node.tag==='input'&&type==='radio')throw Error('source_model_radio_value_semantics_unproven');
          bindings.push({tag:node.tag,attribute:node.tag==='input'&&type==='checkbox'?'checked':'value',path,
            input_type:node.tag==='input'?type:null,value_semantics_proven:false,
            no_custom_checkbox_value:!node.props.some(prop=>prop.name==='value'||['true-value','false-value'].includes(prop.name)
              ||prop.type===7&&prop.name==='bind'&&['value','true-value','false-value'].includes(prop.arg?.content))});
        }
      }for(const child of node.children??[])visitSource(child)}
      function visitTarget(node){for(const prop of node.props??[])if(prop.x){
        const expr=prop.expr;
        if(expr?.type!==4||expr.paths.some(part=>![1,2].includes(part.type)))throw Error('source_model_target_static_accessor_required');
        targets.push({tag:node.tagName,attribute:prop.name,path:expr.paths.map(part=>String(part.value))});
      }for(const child of node.children??[])visitTarget(child)}
      visitSource(dom.parse(template(owner,true)));visitTarget(san.parseTemplate(template(owner,false)));
      const available=targets.map(item=>JSON.stringify(item)),targetText=template(owner,false),targetElements=[];
      function targetLocations(node){if(node.type===1)for(const prop of node.props??[])if(prop.type===6&&prop.value){
        const found=/^\{=([\s\S]*?)=\}$/.exec(prop.value.content.trim());
        if(found)targetElements.push({tag:node.tag,attribute:prop.name,path:parts(found[1].trim()),node,prop});
      }for(const child of node.children??[])targetLocations(child)}
      targetLocations(dom.parse(targetText));
      for(const binding of bindings){const token=JSON.stringify({tag:binding.tag,attribute:binding.attribute,path:binding.path}),at=available.indexOf(token);
        const matchingElements=targetElements.filter(item=>item.tag===binding.tag&&item.attribute===(at===-1?'value':binding.attribute)
          &&JSON.stringify(item.path)===JSON.stringify(binding.path));
        if(binding.tag==='input'&&matchingElements.length){
          const sameType=matchingElements.some(item=>{
            const types=item.node.props.filter(prop=>prop.type===6&&prop.name==='type');
            return types.length<=1&&(types[0]?.value?.content??'text')===binding.input_type;
          });
          if(!sameType)throw Error('source_model_target_input_type_mismatch');
        }
        if(at===-1){
          const alternate=JSON.stringify({tag:binding.tag,attribute:'value',path:binding.path}),index=available.indexOf(alternate),
            witness=defaultValue(owner,binding.path),matches=targetElements.filter(item=>item.tag===binding.tag&&item.attribute==='value'&&JSON.stringify(item.path)===JSON.stringify(binding.path));
          if(binding.input_type!=='checkbox'||!binding.no_custom_checkbox_value||index===-1||!t.isBooleanLiteral(witness)||matches.length!==1
            ||matches[0].node.props.some(prop=>prop.name==='checked'))throw Error('source_model_matching_target_binding_missing');
          const match=matches[0];available.splice(index,1);
          row.template_repairs.push({start:match.prop.loc.start.offset,end:match.prop.loc.start.offset+match.prop.name.length,replacement:'checked',
            kind:'source_default_boolean_checkbox_attribute',path:binding.path,
            witness_scope:'declared_source_default_and_registered_parent_prop_links_not_arbitrary_external_values'});
        }else available.splice(at,1);
        if(binding.path.length>1&&!row.nested_paths.some(path=>JSON.stringify(path)===JSON.stringify(binding.path)))row.nested_paths.push(binding.path);
        if(binding.tag==='input'&&binding.input_type==='number'&&!row.numeric_paths.some(path=>JSON.stringify(path)===JSON.stringify(binding.path)))row.numeric_paths.push(binding.path);
      }
      if(available.length)throw Error('source_model_extra_target_two_way_binding');
      row.bindings=bindings;row.eligible=true;
      if(row.template_repairs.length){let changed=targetText;for(const edit of [...row.template_repairs].sort((a,b)=>b.start-a.start))changed=changed.slice(0,edit.start)+edit.replacement+changed.slice(edit.end);
        row.template_before_sha256=crypto.createHash('sha256').update(targetText).digest('hex');row.repaired_template=changed;
      }
      const registry=h.one(owner.source,'components')?.value;
      if(h.safe(registry))for(const item of registry.properties){const tag=key(item).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),a=h.registered(sa,owner.source,tag,false),b=h.registered(ta,owner.target,tag,true);
        if(!a||!b)throw Error('source_model_registered_owner_pair_missing');queue.push({source:a.object,target:b.object,path:owner.path+'.components.'+tag,parent:owner,tag});}
    }
    return {...result,eligible:true,source_sha256:crypto.createHash('sha256').update(source).digest('hex'),target_sha256:crypto.createHash('sha256').update(code).digest('hex')};
  }catch(error){return {...result,error:error.message};}
}
exports.compile=compile;
if(require.main===module){const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(compile(input.source,input.code)));}

