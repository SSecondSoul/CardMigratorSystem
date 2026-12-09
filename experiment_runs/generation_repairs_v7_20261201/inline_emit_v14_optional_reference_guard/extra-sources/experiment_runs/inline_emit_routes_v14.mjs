// Development-only source event route proposal. Restore only fully accounted
// native event -> private helper -> two-argument parent routes.
import {templateRegions,mapRegionPlans} from '../migration_system/browser/attribute-syntax.mjs'

export function inlineEmitRouteEdits(source,code,require){
  const parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default,
    generate=require('@babel/generator').default,dom=require('@vue/compiler-dom'),{parse}=require('@vue/compiler-sfc'),
    {one,safe,method,walk,sourceParent,registered}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const own=(n,k)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&t.isIdentifier(n.property,{name:k});
  const plain=s=>typeof s==='string'&&/^[A-Za-z][A-Za-z0-9_]*$/.test(s)&&!['__proto__','constructor','prototype','data','watch','fire'].includes(s);
  const print=n=>generate(n,{compact:true,comments:false}).code;
  const expr=s=>parser.parseExpression(s);
  const attrs=(n,source)=>n.props.filter(p=>source?p.type===7&&p.name==='on'&&p.arg?.isStatic:p.type===6&&p.name.startsWith('on-'));
  const eventName=(p,source)=>source?p.arg.content:p.name.slice(3);
  const eventExpr=(p,source)=>expr(source?p.exp.content:p.value.content);
  const quoted=(p,source)=>source?p.exp?.loc:p.value?.loc;
  function nodes(region){const out=[];const visit=(n,path)=>{let i=0;for(const c of n.children??[])if(c.type===1){
    const here=path+'/'+c.tag+'['+i+++']';out.push({n:c,path:here});visit(c,here);}};visit(dom.parse(region.text),'');return out;}
  const signature=(n,source)=>JSON.stringify(n.props.filter(p=>source?p.type===7&&['for','if','else-if','else'].includes(p.name)
    :p.type===6&&/^s-(?:for|if|elif|else)$/.test(p.name)).map(p=>[source?p.name:p.name.slice(2).replace('elif','else-if'),
      (source?p.exp?.content:p.value?.content)?.replace(/\s+/g,' ').trim()??'']));
  const sourceEmit=n=>t.isCallExpression(n)&&!n.optional&&t.isIdentifier(n.callee,{name:'$emit'})
    &&n.arguments.length===3&&t.isStringLiteral(n.arguments[0])&&t.isStringLiteral(n.arguments[1]);
  const eventValue=n=>t.isMemberExpression(n)&&!n.computed&&['value','checked'].includes(n.property.name)
    &&t.isMemberExpression(n.object)&&!n.object.computed&&t.isIdentifier(n.object.property,{name:'target'})
    &&t.isIdentifier(n.object.object,{name:'$event'});
  const privateMethod=(o,name)=>{const p=one(o,name),m=t.isObjectMethod(p)?p:p?.value;
    return m&&(t.isObjectMethod(m)&&m.kind==='method'||t.isFunctionExpression(m)&&!m.id)
      &&!m.async&&!m.generator&&m.params.every(t.isIdentifier)&&!m.body.directives?.length
      &&new Set(m.params.map(p=>p.name)).size===m.params.length?m:null;};
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return [];
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta);
    if(!safe(sr)||!safe(tr)||['mixins','extends','setup'].some(k=>one(sr,k)||one(tr,k)))return [];
    let scope;traverse(ta,{Program(p){scope=p.scope;p.stop();}});
    const san=scope.getBinding('san'),native=san?.path.node.init;
    if(scope.getBinding('module')||scope.getBinding('require')||san?.kind!=='const'||!san.constant
      ||!t.isCallExpression(native)||!t.isIdentifier(native.callee,{name:'require'})||native.arguments.length!==1
      ||!t.isStringLiteral(native.arguments[0],{value:'san'}))return [];
    let unsafe=false;
    walk(ta,n=>{if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)||t.isUnaryExpression(n,{operator:'delete'})){
      let root=n.left??n.argument;while(t.isMemberExpression(root))root=root.object;
      if(t.isIdentifier(root)&&['san','DataTypes'].includes(root.name))unsafe=true;}
      if(t.isCallExpression(n)&&t.isIdentifier(n.callee,{name:'require'})&&n.arguments.length===1
        &&t.isStringLiteral(n.arguments[0],{value:'san'})&&n!==native)unsafe=true;});
    for(const ref of san.referencePaths)if(!ref.parentPath.isMemberExpression()||ref.parent.object!==ref.node||ref.parent.computed)unsafe=true;
    for(const ref of san.referencePaths)if(ref.parent.property?.name==='DataTypes'){
      const p=ref.parentPath.parentPath;
      if(!(p.isMemberExpression()&&!p.node.computed)&&!(p.isVariableDeclarator()&&t.isIdentifier(p.node.id,{name:'DataTypes'})))unsafe=true;}
    const typeBinding=scope.getBinding('DataTypes');
    if(typeBinding){if(typeBinding.kind!=='const'||!typeBinding.constant||print(typeBinding.path.node.init)!=='san.DataTypes')unsafe=true;
      for(const ref of typeBinding.referencePaths)if(!ref.parentPath.isMemberExpression()||ref.parent.object!==ref.node||ref.parent.computed)unsafe=true;}
    if(unsafe)return [];
    const left=templateRegions(source,require,true),right=templateRegions(code,require),outerA=left.find(r=>r.outer),outerB=right.find(r=>r.outer);
    if(!outerA||!outerB)return [];
    const parentsA=nodes(outerA),parentsB=nodes(outerB),registry=one(sr,'components')?.value;
    if(!safe(registry))return [];
    const plans=[],script=[],visited=new Set();
    for(const reg of registry.properties){
      const tag=key(reg).replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase();
      if(visited.has(tag))continue;visited.add(tag);
      const sourceChild=registered(sa,sr,tag,false),targetChild=registered(ta,tr,tag,true);
      if(!sourceChild||!targetChild)continue;
      const s=sourceChild.object,d=targetChild.object;
      if(['methods','computed','mixins','extends','setup','render','directives','watch','data','beforeCreate','created'].some(k=>one(s,k))
        ||['mixins','extends','setup','render','directives','fire'].some(k=>one(d,k)))continue;
      const ar=left.filter(r=>r.owner?.start===s.start),br=right.filter(r=>r.owner?.start===d.start);
      if(ar.length!==1||br.length!==1)continue;
      const src=nodes(ar[0]),dst=nodes(br[0]);
      if(src.length!==dst.length||src.some((r,i)=>r.path!==dst[i].path||signature(r.n,true)!==signature(dst[i].n,false)))continue;
      const entries=[];
      for(let i=0;i<src.length;i++)for(const p of attrs(src[i].n,true)){
        let call;try{call=eventExpr(p,true);}catch{continue;}
        if(sourceEmit(call)&&eventValue(call.arguments[2])&&!p.modifiers.length
          &&['input','select','textarea','button'].includes(src[i].n.tag)&&src[i].n.ns===0
          &&!src[i].n.props.some(q=>q.type===7&&!['bind','on','if','else-if','else','for'].includes(q.name))){
          const found=attrs(dst[i].n,false).filter(q=>eventName(q,false)===eventName(p,true));
          if(found.length===1)entries.push({source:call,target:found[0],region:br[0]});}}
      for(const event of new Set(entries.map(e=>e.source.arguments[0].value))){
        const group=entries.filter(e=>e.source.arguments[0].value===event),receivers=[],helperDefs=new Map();let valid=true;
        // All source emissions of this event must be these direct native sites.
        const allSource=[];for(const row of src)for(const p of attrs(row.n,true)){let n;try{n=eventExpr(p,true);}catch{valid=false;break;}
          walk(n,q=>{if(t.isCallExpression(q)&&t.isIdentifier(q.callee,{name:'$emit'})
            &&(!t.isStringLiteral(q.arguments[0])||q.arguments[0].value===event))allSource.push(q);});}
        if(allSource.length!==group.length)continue;
        const consumers=parentsA.filter(r=>r.n.tag===tag),targetConsumers=parentsB.filter(r=>r.n.tag===tag);
        if(!consumers.length||consumers.length!==targetConsumers.length)continue;
        for(const row of consumers){
          const peer=targetConsumers.find(r=>r.path===row.path),a=attrs(row.n,true).filter(p=>eventName(p,true)===event),
            b=peer&&attrs(peer.n,false).filter(p=>eventName(p,false)===event);
          if(!peer||signature(row.n,true)!==signature(peer.n,false)||a.length!==1||b.length!==1||a[0].modifiers.length
            ||row.n.props.some(p=>p.type===6&&['ref','is','slot-scope','scope'].includes(p.name)
              ||p.type===7&&(!p.arg&&['bind','on'].includes(p.name)||['slot'].includes(p.name)
                ||p.name==='bind'&&['ref','is'].includes(p.arg?.content)))){valid=false;break;}
          const reference=eventExpr(a[0],true),name=t.isIdentifier(reference)&&reference.name,
            original=name&&method(one(sr,'methods')?.value,name),actual=name&&method(tr,name);
          if(!original||!actual||original.params.length!==2||actual.params.length!==2
            ||!original.params.every((p,i)=>t.isIdentifier(p)&&plain(p.name)&&t.isIdentifier(actual.params[i],{name:p.name}))){valid=false;break;}
          const fields=original.params.map(p=>p.name),desired=name+'('+fields.map(f=>'$event.'+f).join(',')+')',got=eventExpr(b[0],false);
          if(!t.isIdentifier(got,{name})&&print(got)!==desired){valid=false;break;}
          receivers.push({property:b[0],desired,fields});
        }
        if(!valid||new Set(receivers.map(r=>r.fields.join(','))).size!==1)continue;
        const fields=receivers[0].fields;
        for(const entry of group){
          const call=eventExpr(entry.target,false),name=t.isCallExpression(call)&&t.isIdentifier(call.callee)&&call.callee.name,
            m=name&&privateMethod(d,name);
          if(!m||!plain(name)||one(s,name)||m.params.length!==2||!m.params.every(t.isIdentifier)||m.params.some(p=>p.name==='Number')
            ||![1,2].includes(call.arguments.length)||!t.isStringLiteral(call.arguments[0],{value:entry.source.arguments[1].value})
            ||call.arguments.length===2&&!t.isIdentifier(call.arguments[1],{name:'$event'})){valid=false;break;}
          const statements=m.body.body,last=statements.at(-1),fire=t.isExpressionStatement(last)&&last.expression,
            known=new Set(m.params.map(p=>p.name));
          const pure=n=>t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
            ||t.isIdentifier(n)&&known.has(n.name)||t.isConditionalExpression(n)&&pure(n.test)&&pure(n.consequent)&&pure(n.alternate)
            ||t.isBinaryExpression(n)&&['===','!==','==','!='].includes(n.operator)&&pure(n.left)&&pure(n.right)
            ||eventValue(t.isMemberExpression(n)&&!n.computed&&t.isMemberExpression(n.object)&&!n.object.computed
              &&t.isIdentifier(n.object.property,{name:'target'})&&t.isIdentifier(n.object.object,{name:m.params[1].name})
              ?t.memberExpression(t.memberExpression(t.identifier('$event'),t.identifier('target')),t.cloneNode(n.property)):null)
            ||t.isCallExpression(n)&&t.isIdentifier(n.callee,{name:'Number'})&&!scope.getBinding('Number')&&n.arguments.length===1&&pure(n.arguments[0]);
          for(const statement of statements.slice(0,-1)){
            if(!t.isVariableDeclaration(statement,{kind:'const'})||statement.declarations.some(p=>!t.isIdentifier(p.id)||p.id.name==='Number'||known.has(p.id.name)||!pure(p.init))){valid=false;break;}
            statement.declarations.forEach(p=>known.add(p.id.name));}
          if(!valid||!t.isCallExpression(fire)||fire.optional||!own(fire.callee,'fire')||fire.arguments.length!==3
            ||!t.isStringLiteral(fire.arguments[0],{value:event})||!t.isIdentifier(fire.arguments[1],{name:m.params[0].name})
            ||!pure(fire.arguments[2])){valid=false;break;}
          helperDefs.set(name,m);entry.helper=name;
        }
        if(!valid)continue;
        for(const [name,m]of helperDefs){
          const uses=group.filter(e=>e.helper===name).length,escaped=name.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
          if([...br[0].text.matchAll(new RegExp('(?<![\\w$])'+escaped+'(?![\\w$])','g'))].length!==uses){valid=false;break;}
          walk(d,n=>{if((t.isMemberExpression(n)||t.isOptionalMemberExpression(n))&&t.isThisExpression(n.object)
              &&(n.computed||t.isIdentifier(n.property,{name})))valid=false;
            for(const v of Object.values(n))if(t.isThisExpression(v)&&!((t.isMemberExpression(n)||t.isOptionalMemberExpression(n))&&n.object===v))valid=false;});}
        if(!valid)continue;
        const propNames=one(s,'props')?.value;
        const usedNames=new Set([...d.properties.map(key),...(one(d,'dataTypes')?.value?.properties??[]).map(key),
          ...(t.isArrayExpression(propNames)?propNames.elements.filter(t.isStringLiteral).map(p=>p.value):(propNames?.properties??[]).map(key))]),newMethods=[];
        for(const entry of group){let name='__sourceInlineEmit';let i=0;while(usedNames.has(name))name='__sourceInlineEmit'+(++i);usedNames.add(name);
          const value=t.cloneNode(entry.source.arguments[2],true);value.object.object=t.identifier('event');
          const fn=t.objectMethod('method',t.identifier(name),[t.identifier('event')],t.blockStatement([
            t.expressionStatement(t.callExpression(expr('this.fire'),[t.stringLiteral(event),t.objectExpression([
              t.objectProperty(t.identifier(fields[0]),t.cloneNode(entry.source.arguments[1],true)),
              t.objectProperty(t.identifier(fields[1]),value)])]))]));newMethods.push(print(fn));
          plans.push({start:entry.region.offset+entry.target.loc.start.offset,end:entry.region.offset+entry.target.loc.end.offset,
            replacement:eventName(entry.target,false).replace(/^/,'on-')+'="'+name+'($event)"',rule:'staged_source_inline_emit_route_v14'});}
        for(const r of receivers)plans.push({start:outerB.offset+r.property.loc.start.offset,end:outerB.offset+r.property.loc.end.offset,
          replacement:'on-'+event+'="'+r.desired+'"',rule:'staged_source_inline_emit_route_v14'});
        const kept=d.properties.filter(p=>!helperDefs.has(key(p))).map(p=>y.content.slice(p.start,p.end));
        script.push({start:y.loc.start.offset+d.start,end:y.loc.start.offset+d.end,replacement:'{'+[...kept,...newMethods].join(',')+'}',rule:'staged_source_inline_emit_route_v14'});
      }
    }
    // Template edits inside replaced objects must be applied to their own
    // original literal first; overlapping byte edits are never guessed.
    const mapped=mapRegionPlans(plans,right),out=[];
    for(const edit of script){const inner=mapped.filter(p=>p.start>=edit.start&&p.end<=edit.end);
      // Rebuild the object only after its kept template literal is updated.
      for(const p of inner.sort((a,b)=>b.start-a.start)){
        const original=code.slice(p.start,p.end);
        const occurrences=edit.replacement.split(original).length-1;if(occurrences!==1)return [];
        edit.replacement=edit.replacement.replace(original,p.replacement);}
      out.push(edit);}
    out.push(...mapped.filter(p=>!script.some(s=>p.start>=s.start&&p.end<=s.end)));
    out.sort((a,b)=>b.start-a.start);return out.some((e,i)=>i&&e.end>out[i-1].start)?[]:out;
  }catch{return [];}
}
