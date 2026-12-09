'use strict';
// Source-bound owner inventory + actual San binding/loop routes. No component
// names, manual field lists, mutation waiver or source-to-target generation.
const {createRequire}=require('node:module'),path=require('node:path');
const engine=createRequire(path.join(__dirname,'../migration_system/engine/package.json'));
function templateNoticeRoutes(template,componentTags,require=engine){
  const dom=require('@vue/compiler-dom'),parser=require('@babel/parser'),t=require('@babel/types'),
    {key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const result={eligible:false,loops:[],component_props:[],conflicts:[],production_admission:false};
  const normal=s=>s.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase(),tags=new Set(componentTags.map(normal));
  try{
    require('san').parseTemplate(template);
    const errors=[],tree=dom.parse(template,{onError:e=>errors.push(e)});if(errors.length)throw Error('target_template_parse_failed');
    function dataPath(node,aliases){
      if(t.isIdentifier(node))return aliases.has(node.name)?aliases.get(node.name):[node.name];
      if(t.isMemberExpression(node)&&!node.optional){
        const base=dataPath(node.object,aliases),name=node.computed?(t.isStringLiteral(node.property)||t.isNumericLiteral(node.property)?node.property.value:null):node.property.name;
        if(base&&name!==null&&!['constructor','prototype','__proto__','*'].includes(name))return base.concat(name);
      }
      return null;
    }
    function walk(node,aliases=new Map(),at=[]){
      let i=0;for(const child of node.children??[]){
        if(child.type!==1)continue;const location=at.concat(i++),locals=new Map(aliases);
        const fors=child.props.filter(p=>p.type===6&&p.name==='s-for');
        if(fors.length>1)throw Error('duplicate_owner_loop');
        if(fors.length){
          const match=/^\s*([A-Za-z_$][\w$]*)(?:\s*,\s*([A-Za-z_$][\w$]*))?\s+in\s+([\s\S]+?)(?:\s+trackby\s+[\s\S]+)?\s*$/.exec(fors[0].value?.content??'');
          if(!match)throw Error('owner_loop_scope_unproven');
          const expression=parser.parseExpression(match[3]),parts=dataPath(expression,locals);
          if(parts){result.loops.push({path:parts,location});locals.set(match[1],parts.concat('*'));}
          else if(t.isArrayExpression(expression)&&expression.elements.every(p=>t.isNumericLiteral(p)||t.isStringLiteral(p)))locals.set(match[1],null);
          else throw Error('owner_loop_collection_unproven');
          if(match[2])locals.set(match[2],null);
        }
        if(normal(child.tag)==='component')throw Error('dynamic_component_owner_unproven');
        if(tags.has(normal(child.tag)))for(const p of child.props){
          if(p.type!==6||p.name.startsWith('on-')||p.name.startsWith('s-')||!p.value)continue;
          const match=/^\s*\{\{([\s\S]*?)\}\}\s*$/.exec(p.value.content);
          if(!match)continue;
          const parts=dataPath(parser.parseExpression(match[1]),locals);
          if(parts)result.component_props.push({tag:normal(child.tag),prop:p.name,path:parts,location});
        }
        walk(child,locals,location);
      }
    }
    walk(tree);
    const prefix=(a,b)=>a.length<=b.length&&a.every((v,i)=>v==='*'||b[i]==='*'||v===b[i]);
    for(const loop of result.loops)for(const prop of result.component_props)if(prefix(prop.path,loop.path))
      result.conflicts.push({loop,prop,reason:'same_owner_loop_and_shared_array_ancestor_prop_would_double_apply_splice'});
    result.eligible=result.conflicts.length===0;
    return result;
  }catch(e){return {...result,reason:e.message};}
}

function ownerNoticePlan(source,code,require=engine){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    h=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const result={eligible:false,owners:[],reviews:[],production_admission:false,source_mutation_emitter_implemented:false};
  const norm=s=>s.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase();
  try{
    const a=parse(source),b=parse(code);if(a.errors.length||b.errors.length||!a.descriptor.script||!b.descriptor.script)throw Error('owner_sfc_parse_failed');
    const sa=parser.parse(a.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(b.descriptor.script.content,{sourceType:'unambiguous'}),
      root=h.sourceParent(sa),target=parentOf(ta);
    if(!h.safe(root)||!h.safe(target))throw Error('unproven_parent_owner');
    const owners=[{source:root,target,path:'parent',parent:true}],seen=new Set();
    for(const owner of owners){
      if(seen.has(owner.source))throw Error('reused_owner_definition_requires_occurrence_proof');seen.add(owner.source);
      const srcRegistry=h.one(owner.source,'components')?.value,tarRegistry=h.one(owner.target,'components')?.value,
        sourceTags=h.safe(srcRegistry)?srcRegistry.properties.map(p=>norm(key(p))):[],targetTags=h.safe(tarRegistry)?tarRegistry.properties.map(p=>norm(key(p))):[];
      if(JSON.stringify([...sourceTags].sort())!==JSON.stringify([...targetTags].sort()))throw Error('source_target_component_registry_drift');
      const template=owner.parent?b.descriptor.template?.content:(()=>{const p=h.one(owner.target,'template')?.value;
        return t.isStringLiteral(p)?p.value:t.isTemplateLiteral(p)&&!p.expressions.length?p.quasis[0].value.cooked:null;})();
      if(template===null||template===undefined)throw Error('owner_template_unproven');
      const routes=templateNoticeRoutes(template,targetTags,require),sourceFields=[...h.declared(owner.source,true)].sort(),targetFields=h.declared(owner.target,false);
      if(sourceFields.some(name=>!targetFields.has(name)))throw Error('declared_owner_state_missing_in_target');
      result.owners.push({path:owner.path,fields:sourceFields,routes,registered_owner_pair_proven:true,
        ordinary_state_graph_and_mutation_equivalence_proven:false});
      for(const tag of sourceTags){const x=h.registered(sa,owner.source,tag,false),y=h.registered(ta,owner.target,tag,true);
        if(!x||!y)throw Error('registered_owner_binding_unproven:'+tag);
        owners.push({source:x.object,target:y.object,path:owner.path+'.components.'+tag,parent:false});}
    }
    result.eligible=result.owners.every(owner=>owner.routes.eligible);return result;
  }catch(e){result.reviews.push({reason:e.message});return result;}
}

// The emitter must refuse a route conflict BEFORE it wraps a mutation. This
// adapter only consumes a validated conflict-free plan, never guesses at run time.
function createOwnerNotice(component,plan){
  if(!plan?.eligible||plan.conflicts?.length)throw Error('owner_notice_route_not_proven');
  return change=>{
    if(change.type!==2)return component.data.fire(change);
    const actual=change.expr.paths.map(p=>p.value),ownsLoop=plan.loops.some(row=>row.path.length===actual.length&&row.path.every((part,i)=>part==='*'||Object.is(part,actual[i])));
    component.data.fire(ownsLoop?change:{...change,type:1,value:component.data.get(change.expr)});
  };
}
exports.templateNoticeRoutes=templateNoticeRoutes;exports.ownerNoticePlan=ownerNoticePlan;exports.createOwnerNotice=createOwnerNotice;
if(require.main===module){try{const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(
  input.template!==undefined?templateNoticeRoutes(input.template,input.tags??[]):ownerNoticePlan(input.source,input.code)));}
catch(e){process.stdout.write(JSON.stringify({eligible:false,error:e.message,production_admission:false}));}}
