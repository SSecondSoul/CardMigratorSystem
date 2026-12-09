// Development proposal: a keyed source component loop misplaced on its static
// single-child wrapper. Not a component compiler or a general VNode-key adapter.
import {templateRegions,mapRegionPlans} from './attribute-syntax.mjs'

function proposedComponentLoopPlacementEdits(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    dom=require('@vue/compiler-dom'),generate=require('@babel/generator').default,
    {one,safe,sourceParent,registered,clean}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const canon=text=>generate(clean(parser.parseExpression(text)),{compact:true,comments:false}).code;
  const tag=name=>name.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase();
  const live=n=>(n.children??[]).filter(c=>c.type!==3&&(c.type!==2||c.content.trim()));
  const rows=text=>{const result=[];function visit(n,path,ancestors){let i=0;for(const c of n.children??[])if(c.type===1){
    const here=path+'/'+c.tag+'['+i+++']';result.push({node:c,path:here,ancestors});visit(c,here,[...ancestors,c]);}}
    visit(dom.parse(text),'',[]);return result;};
  const raw=(n,name)=>n.props.filter(p=>p.type===6&&p.name===name);
  const directives=(n,name)=>n.props.filter(p=>p.type===7&&p.name===name);
  const bound=(n,name)=>directives(n,'bind').filter(p=>p.arg?.isStatic&&p.arg.content===name&&!p.modifiers.length);
  const loop=text=>{const m=/^\s*\(?\s*([A-Za-z][\w]*)\s*(?:,\s*([A-Za-z][\w]*))?\s*\)?\s+in\s+([A-Za-z][\w]*(?:\.[A-Za-z][\w]*)*)(?:\s+trackby\s+([A-Za-z][\w]*(?:\.[A-Za-z][\w]*)*))?\s*$/.exec(text??'');
    return m&&{aliases:[m[1],m[2]].filter(Boolean),collection:m[3],track:m[4]};};
  const signature=(n,vue)=>JSON.stringify(n.props.filter(p=>vue?p.type===7&&['for','if','else-if','else'].includes(p.name):
      p.type===6&&['s-for','s-if','s-else-if','s-else'].includes(p.name)).map(p=>{
    const kind=vue?p.name:p.name.slice(2),text=(vue?p.exp?.content:p.value?.content)??'';
    if(kind==='for'){const l=loop(text);if(!l)throw Error('unsupported_scope');return [kind,l.aliases,l.collection];}
    return [kind,text?canon(text):''];}));
  const staticAttrs=(n,omit=[])=>{
    if(n.props.some(p=>p.type!==6||!omit.includes(p.name)&&(/^on-|^s-/.test(p.name)||/[{}]/.test(p.value?.content??''))))return null;
    const pairs=n.props.filter(p=>!omit.includes(p.name)).map(p=>[p.name,p.value?.content??null]);
    if(new Set(pairs.map(p=>p[0])).size!==pairs.length)return null;
    return JSON.stringify(pairs.sort((a,b)=>a[0].localeCompare(b[0])));
  };
  try{
    const a=parse(source),b=parse(code),x=a.descriptor.script,y=b.descriptor.script;
    if(a.errors.length||b.errors.length||!x||!y||a.descriptor.scriptSetup||b.descriptor.scriptSetup)return [];
    const sa=parser.parse(x.content,{sourceType:'unambiguous'}),ta=parser.parse(y.content,{sourceType:'unambiguous'}),sr=sourceParent(sa),tr=parentOf(ta);
    if(!safe(sr)||!safe(tr))return [];
    const originals=templateRegions(source,require,true),targets=templateRegions(code,require),queue=[[sr,tr]],seen=new Set(),plans=[];
    while(queue.length){const [s,d]=queue.shift();if(seen.has(d))continue;seen.add(d);
      if(['mixins','extends','setup','directives','render'].some(k=>one(s,k)||one(d,k)))continue;
      const registry=one(s,'components')?.value;if(!safe(registry))continue;
      const children=new Map();
      for(const p of registry.properties){const name=tag(key(p)),left=registered(sa,s,name,false),right=registered(ta,d,name,true);
        if(left&&right){children.set(name,[left.object,right.object]);queue.push([left.object,right.object]);}}
      const left=originals.filter(r=>r.owner?.start===s.start),right=targets.filter(r=>r.owner?.start===d.start);
      if(left.length!==1||right.length!==1)continue;
      const expected=rows(left[0].text),actual=rows(right[0].text);
      for(const row of actual){
        const sourceRows=expected.filter(r=>r.path===row.path);if(sourceRows.length!==1)continue;
        const before=sourceRows[0],u=before.node,v=row.node,sourceChildren=live(u),targetChildren=live(v);
        if(u.tag!==v.tag||!require('@vue/shared').isHTMLTag(u.tag)||sourceChildren.length!==1||targetChildren.length!==1
          ||sourceChildren[0].type!==1||targetChildren[0].type!==1)continue;
        const child=sourceChildren[0],target=targetChildren[0],pair=children.get(child.tag);
        if(!pair||child.tag!==target.tag||live(child).length||live(target).length)continue;
        if(['mixins','extends','setup','directives','render'].some(k=>one(pair[0],k)||one(pair[1],k)))continue;
        const sourceLoop=directives(child,'for'),sourceKey=bound(child,'key'),targetLoop=raw(v,'s-for'),targetKeys=raw(target,'key');
        if(sourceLoop.length!==1||sourceLoop[0].modifiers.length||sourceKey.length!==1
          ||targetLoop.length!==1||!targetLoop[0].value||targetKeys.length>1||raw(target,'s-for').length
          ||child.props.some(p=>p.type===7&&!['for','bind','on'].includes(p.name)
            ||p.type===7&&p.name==='bind'&&(!p.arg?.isStatic||p.modifiers.length))
          ||target.props.some(p=>p.type===6&&/^s-/.test(p.name)))continue;
        const sl=loop(sourceLoop[0].exp?.content),tl=loop(targetLoop[0].value.content),keyText=sourceKey[0].exp?.content;
        if(!sl||sl.track||!tl||!tl.track||JSON.stringify(sl.aliases)!==JSON.stringify(tl.aliases)
          ||sl.collection!==tl.collection||canon(keyText)!==canon(tl.track)
          ||!sl.aliases.some(name=>keyText===name||keyText.startsWith(name+'.')))continue;
        const prefix=staticAttrs(u),suffix=staticAttrs(v,['s-for']);if(prefix===null||prefix!==suffix)continue;
        if(one(one(pair[0],'props')?.value,'key')||one(one(pair[1],'dataTypes')?.value,'key'))continue;
        let proven=before.ancestors.length===row.ancestors.length;
        for(let i=0;proven&&i<before.ancestors.length;i++){
          const p=before.ancestors[i],q=row.ancestors[i];
          if(p.tag!==q.tag||signature(p,true)!==signature(q,false)
            ||p.props.some(p=>p.type===7&&(['html','text','slot','pre'].includes(p.name)||p.name==='bind'&&!p.arg)))proven=false;
        }
        if(!proven)continue;
        if(targetKeys.length){const p=targetKeys[0],value=p.value?.content,match=/^\s*(?:\{=([\s\S]+)=\}|\{\{([\s\S]+)\}\})\s*$/.exec(value??'');
          if(!match||canon(match[1]??match[2])!==canon(keyText))continue;}
        const base=right[0].offset;
        plans.push({start:base+targetLoop[0].loc.start.offset,end:base+targetLoop[0].loc.end.offset,replacement:'',rule:'source_registered_component_loop_child_v22'},
          {start:base+target.loc.start.offset+1+target.tag.length,end:base+target.loc.start.offset+1+target.tag.length,
            replacement:' '+targetLoop[0].loc.source,rule:'source_registered_component_loop_child_v22'});
        if(targetKeys.length)plans.push({start:base+targetKeys[0].loc.start.offset,end:base+targetKeys[0].loc.end.offset,
          replacement:'',rule:'source_loop_key_carried_by_native_trackby_v22'});
      }
    }
    return mapRegionPlans(plans,targets);
  }catch{return [];}
}


// Development-only bounded refinement of the v22 layout proposal.
// San 3.15.6 trackby does not preserve every keyed custom-component instance.
// Thus only a source/target pair with no local state, hooks, refs or intrinsic
// DOM state and a closed read-only renderer is eligible. This does not claim
// arbitrary component identity or arbitrary external public-instance equality.



export function componentLoopPlacementEdits(source,code,require){
  const {parse}=require('@vue/compiler-sfc'),parser=require('@babel/parser'),t=require('@babel/types'),
    traverse=require('@babel/traverse').default,dom=require('@vue/compiler-dom'),
    {one,safe,sourceParent,registered}=require('./migration_pipeline/utils/source_render_call_semantics.cjs'),
    {parentOf,key}=require('./migration_pipeline/utils/inline_identifier_recovery.cjs');
  const tag=name=>name.replace(/([a-z0-9])([A-Z])/g,'$1-$2').toLowerCase();
  const forbidden=new Set(['__proto__','constructor','prototype','$el','$refs','$parent','$root','$children',
    '$attrs','$listeners','$slots','$scopedSlots','$options','$vnode','$forceUpdate','$nextTick',
    'Math','san','DataTypes','require','module','exports']);
  const reserved=new Set(['name','props','emits','template','computed','methods']);
  const nativeOptions=new Set(['data','watch','fire','initData','inited','compiled','created','attached','detached','disposed',
    'beforeCreate','beforeMount','mounted','beforeUpdate','updated','activated','deactivated','beforeDestroy','destroyed',
    'beforeUnmount','unmounted','errorCaptured','captureError','components','dataTypes','filters','messages','messagesHandler',
    'aNode','givenANode','ssr','trimWhitespace','hotspot','inheritAttrs','options','setup','directives','mixins','extends',
    'render','transition','updated','slots','slot','el','owner','parentComponent','ref','nextTick']);
  const allowedHtml=new Set(['div','span','p','section','main','article','aside','header','footer','h1','h2','h3','h4','h5','h6',
    'ul','ol','li','dl','dt','dd','strong','b','em','i','small','s','u','br','hr','table','thead','tbody','tfoot','tr','th','td']);
  const math=new Set(['abs','min','max','round','floor','ceil','trunc','sign','sqrt','pow']);
  const own=(n,name)=>t.isMemberExpression(n)&&!n.computed&&t.isThisExpression(n.object)&&t.isIdentifier(n.property,{name});
  function literal(n){return t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n)
    ||t.isUnaryExpression(n)&&['!','+','-'].includes(n.operator)&&literal(n.argument);}
  function props(o,vue){const p=one(o,vue?'props':'dataTypes')?.value;
    if(vue&&t.isArrayExpression(p)&&p.elements.every(n=>t.isStringLiteral(n)&&!forbidden.has(n.value)))
      return new Set(p.elements.map(n=>n.value));
    if(!safe(p)||p.properties.some(p=>forbidden.has(key(p))||!t.isObjectProperty(p)))return null;
    if(vue){const type=n=>t.isIdentifier(n)&&['String','Number','Boolean','Object','Array'].includes(n.name);
      if(p.properties.some(p=>{const v=p.value;if(type(v))return false;
        return !safe(v)||v.properties.some(q=>!t.isObjectProperty(q)||!['type','required','default'].includes(key(q))
          ||(key(q)==='type'?!type(q.value):!literal(q.value)));}))return null;
    }else{
      const nativeType=n=>t.isMemberExpression(n)&&!n.computed&&t.isIdentifier(n.property)
        &&['string','number','bool','object','array','any'].includes(n.property.name)
        &&(t.isIdentifier(n.object,{name:'DataTypes'})||t.isMemberExpression(n.object)&&!n.object.computed
          &&t.isIdentifier(n.object.object,{name:'san'})&&t.isIdentifier(n.object.property,{name:'DataTypes'}));
      if(p.properties.some(p=>!nativeType(p.value)))return null;
    }
    return new Set(p.properties.map(key));}
  function functionNode(p){const n=t.isObjectMethod(p)?p:p?.value;
    return (t.isObjectMethod(n)&&n.kind==='method'||t.isFunctionExpression(n))&&!n.async&&!n.generator
      &&n.params.every(p=>t.isIdentifier(p)&&!forbidden.has(p.name))?n:null;}
  function nativeNamespace(ast){let binding,valid=true;
    traverse(ast,{Program(p){binding=p.scope.getBinding('san');},AssignmentExpression(p){
      let n=p.node.left;while(t.isMemberExpression(n))n=n.object;
      if(t.isIdentifier(n,{name:'san'})||t.isIdentifier(n,{name:'Math'}))valid=false;
    },UpdateExpression(p){if(t.isIdentifier(p.node.argument,{name:'san'}))valid=false;},
    Scope(p){if(p.scope.hasOwnBinding('Math')||!p.isProgram()&&p.scope.hasOwnBinding('san'))valid=false;},
    ReferencedIdentifier(p){if(p.node.name==='DataTypes'&&!p.scope.getBinding('DataTypes'))valid=false;}});
    const n=binding?.path.node;
    if(!(valid&&binding?.constant&&t.isVariableDeclarator(n)&&t.isCallExpression(n.init)
      &&t.isIdentifier(n.init.callee,{name:'require'})&&n.init.arguments.length===1
      &&t.isStringLiteral(n.init.arguments[0],{value:'san'})
      &&!binding.scope.getBinding('require')))return false;
    if(binding.referencePaths.some(p=>{const m=p.parentPath;
      if(!m.isMemberExpression()||m.node.computed||m.node.object!==p.node)return true;
      if(t.isIdentifier(m.node.property,{name:'defineComponent'}))return !m.parentPath.isCallExpression()||m.parentPath.node.callee!==m.node;
      if(!t.isIdentifier(m.node.property,{name:'DataTypes'}))return true;
      return !(m.parentPath.isVariableDeclarator()&&t.isIdentifier(m.parentPath.node.id,{name:'DataTypes'})
        ||m.parentPath.isMemberExpression()&&!m.parentPath.node.computed&&m.parentPath.node.object===m.node
          &&!m.parentPath.parentPath.isAssignmentExpression()&&!m.parentPath.parentPath.isUpdateExpression()
          &&!m.parentPath.parentPath.isUnaryExpression()&&!m.parentPath.parentPath.isCallExpression());
    }))return false;
    // If a DataTypes alias is used, it must be the immutable native namespace.
    const alias=binding.scope.getBinding('DataTypes');if(!alias)return true;
    return alias.constant&&alias.referencePaths.every(p=>p.parentPath.isMemberExpression()&&!p.parentPath.node.computed
      &&p.parentPath.node.object===p.node&&!p.parentPath.parentPath.isAssignmentExpression()
      &&!p.parentPath.parentPath.isUpdateExpression()&&!p.parentPath.parentPath.isUnaryExpression()
      &&!p.parentPath.parentPath.isCallExpression())
      &&t.isVariableDeclarator(alias.path.node)&&t.isMemberExpression(alias.path.node.init)
      &&!alias.path.node.init.computed&&t.isIdentifier(alias.path.node.init.object,{name:'san'})
      &&t.isIdentifier(alias.path.node.init.property,{name:'DataTypes'});}
  function noScrollableOrAnimatedCss(o,vue){
    const p=one(o,'template')?.value;if(!t.isTemplateLiteral(p)||p.expressions.length)return false;
    const classes=new Set(),computed=one(o,'computed')?.value;let finite=true;
    function values(n,seen=new Set()){
      if(t.isStringLiteral(n))return [n.value];
      if(t.isConditionalExpression(n)){const a=values(n.consequent,seen),b=values(n.alternate,seen);return a&&b?[...a,...b]:null;}
      if(t.isBinaryExpression(n,{operator:'+'})){const a=values(n.left,seen),b=values(n.right,seen);return a&&b?a.flatMap(a=>b.map(b=>a+b)):null;}
      if(t.isObjectExpression(n)&&n.properties.every(p=>t.isObjectProperty(p)&&!p.computed&&key(p)))return n.properties.map(key);
      if(t.isIdentifier(n)&&!seen.has(n.name)){
        const getter=functionNode(one(computed,n.name));if(!getter)return null;
        let result=[],okay=true;function returns(node){if(!node||typeof node!=='object')return;
          if(t.isReturnStatement(node)){const v=values(node.argument,new Set([...seen,n.name]));if(!v)okay=false;else result.push(...v);return;}
          for(const k of t.VISITOR_KEYS[node.type]??[])for(const q of Array.isArray(node[k])?node[k]:[node[k]])returns(q);
        }returns(getter.body);return okay&&result.length?result:null;
      }return null;
    }
    const add=text=>String(text).split(/\s+/).filter(Boolean).forEach(v=>classes.add(v));
    const expression=text=>{try{const v=values(parser.parseExpression(text));if(!v)finite=false;else v.forEach(add);}catch{finite=false;}};
    function visit(n){if(n.type===1)for(const p of n.props){
      if(p.type===7&&p.name==='bind'&&p.arg?.content==='class')expression(p.exp?.content??'');
      if(p.type===7&&p.name==='bind'&&p.arg?.content==='style')finite=false;
      if(p.type===6&&p.name==='class'){
        const text=p.value?.content??'',chunks=[...text.matchAll(/\{\{([\s\S]*?)\}\}|\{=([\s\S]*?)=\}/g)];
        add(text.replace(/\{\{[\s\S]*?\}\}|\{=[\s\S]*?=\}/g,''));for(const c of chunks)expression(c[1]??c[2]);
      }
      if(p.type===6&&p.name==='s-class'){
        const text=p.value?.content??'';
        if(text.includes('{'))expression(text.replace(/^\s*(?:\{\{|\{=)|(?:\}\}|=\})\s*$/g,''));
        else for(const term of text.split(',')){const m=/^\s*([A-Za-z_-][\w-]*)\s*:/.exec(term);if(m)add(m[1]);else finite=false;}
      }
    }for(const c of n.children??[])visit(c);}visit(dom.parse(p.quasis[0].value.cooked));
    try{for(const style of parse(vue?source:code).descriptor.styles){if(style.lang&&style.lang!=='css')return false;
      let okay=true;require('postcss').parse(style.content).walkDecls(d=>{
        if(!/^(?:overflow(?:-[xy])?|animation(?:-[\w-]+)?|scroll-behavior|scroll-snap[\w-]*)$/.test(d.prop))return;
        if(d.prop.startsWith('overflow')&&/^(?:visible|hidden|clip)$/.test(d.value.trim())||d.prop.startsWith('animation')&&d.value.trim()==='none')return;
        const rule=d.parent;if(rule.type!=='rule'){okay=false;return;}
        const selectors=rule.selector.split(',');
        if(!finite||selectors.some(s=>{
          if(/[\[\\]|:(?:is|where|has|not)\s*\(/.test(s))return true;
          const tail=s.trim().split(/[\s>+~]+/).at(-1),names=[...tail.matchAll(/\.([A-Za-z_-][\w-]*)/g)].map(m=>m[1]);
          return !names.length||names.every(name=>classes.has(name));
        }))okay=false;
      });if(!okay)return false;
    }}catch{return false;}return true;
  }
  function closedPair(s,d){
    if(!safe(s)||!safe(d)||s.properties.some(p=>!reserved.has(key(p))))return false;
    const ps=props(s,true),pd=props(d,false);if(!ps||!pd||JSON.stringify([...ps].sort())!==JSON.stringify([...pd].sort()))return false;
    const targetReserved=new Set(['name','dataTypes','initData','template','computed']);
    const sourceMethods=one(s,'methods')?.value,sourceComputed=one(s,'computed')?.value,targetComputed=one(d,'computed')?.value;
    if(sourceMethods&&!safe(sourceMethods)||sourceComputed&&!safe(sourceComputed)||targetComputed&&!safe(targetComputed))return false;
    const sm=new Map((sourceMethods?.properties??[]).map(p=>[key(p),functionNode(p)])),
      sg=new Map((sourceComputed?.properties??[]).map(p=>[key(p),functionNode(p)])),
      tg=new Map((targetComputed?.properties??[]).map(p=>[key(p),functionNode(p)])),tm=new Map();
    for(const p of d.properties)if(!targetReserved.has(key(p))){if(nativeOptions.has(key(p)))return false;tm.set(key(p),functionNode(p));}
    if([...sm,...sg,...tg,...tm].some(([k,v])=>forbidden.has(k)||nativeOptions.has(k)||!v))return false;
    // No state other than prop defaults is permitted on the generated child.
    const init=functionNode(one(d,'initData'));
    if(init){const body=init.body.body;
      if(init.params.length||body.length!==1||!t.isReturnStatement(body[0])||!safe(body[0].argument)
        ||body[0].argument.properties.some(p=>!pd.has(key(p))||!t.isObjectProperty(p)||!literal(p.value)))return false;
    }else if(one(d,'initData'))return false;
    function context(vue){const declared=vue?ps:pd,methods=vue?sm:tm,getters=vue?sg:tg,verified=new Set(),active=new Set();
      function expr(n,locals=new Set(),template=false){
        if(!n)return false;if(literal(n))return true;
        if(t.isIdentifier(n))return !forbidden.has(n.name)&&(locals.has(n.name)||template&&(declared.has(n.name)||getters.has(n.name)&&check(n.name,true)));
        if(t.isThisExpression(n))return false;
        if(t.isMemberExpression(n)&&!n.computed&&t.isIdentifier(n.property)&&!forbidden.has(n.property.name)){
          if(vue&&t.isThisExpression(n.object))return declared.has(n.property.name)||getters.has(n.property.name)&&check(n.property.name,true);
          return expr(n.object,locals,template);
        }
        if(t.isUnaryExpression(n))return ['!','+','-','typeof'].includes(n.operator)&&expr(n.argument,locals,template);
        if(t.isBinaryExpression(n)||t.isLogicalExpression(n))return expr(n.left,locals,template)&&expr(n.right,locals,template);
        if(t.isConditionalExpression(n))return expr(n.test,locals,template)&&expr(n.consequent,locals,template)&&expr(n.alternate,locals,template);
        if(t.isTemplateLiteral(n))return n.expressions.every(n=>expr(n,locals,template));
        if(t.isCallExpression(n)&&!n.optional&&n.arguments.every(a=>!t.isSpreadElement(a)&&expr(a,locals,template))){
          const c=n.callee;
          if(!vue&&t.isMemberExpression(c)&&!c.computed&&own(c.object,'data')&&t.isIdentifier(c.property,{name:'get'})
            &&n.arguments.length===1&&t.isStringLiteral(n.arguments[0])){
            const path=n.arguments[0].value.split('.');return path.every(p=>/^[A-Za-z_$][\w$]*$/.test(p)&&!forbidden.has(p))
              &&(declared.has(path[0])||getters.has(path[0])&&check(path[0],true));}
          if(t.isIdentifier(c)&&template&&methods.has(c.name))return check(c.name,false);
          if(t.isMemberExpression(c)&&!c.computed&&t.isIdentifier(c.property)){
            if(t.isIdentifier(c.object,{name:'Math'})&&math.has(c.property.name))return true;
            if(vue&&t.isThisExpression(c.object)&&methods.has(c.property.name))return check(c.property.name,false);
            if(!vue&&t.isThisExpression(c.object)&&methods.has(c.property.name))return check(c.property.name,false);
            return ['toFixed','toString'].includes(c.property.name)&&expr(c.object,locals,template)
              &&n.arguments.length<2&&n.arguments.every(literal);
          }
        }
        return false;
      }
      function block(statements,locals){for(const s of statements){
        if(t.isReturnStatement(s)){if(!expr(s.argument,locals))return false;}
        else if(t.isIfStatement(s)){if(!expr(s.test,locals)||!block(t.isBlockStatement(s.consequent)?s.consequent.body:[s.consequent],new Set(locals))
          ||s.alternate&&!block(t.isBlockStatement(s.alternate)?s.alternate.body:[s.alternate],new Set(locals)))return false;}
        else if(t.isVariableDeclaration(s)&&s.kind==='const'){
          for(const p of s.declarations){if(!t.isIdentifier(p.id)||locals.has(p.id.name)||!expr(p.init,locals))return false;locals.add(p.id.name);}
        }else return false;
      }return true;}
      function check(name,getter){const id=(getter?'g:':'m:')+name;if(verified.has(id))return true;if(active.has(id))return false;
        const f=(getter?getters:methods).get(name);if(!f||getter&&f.params.length)return false;active.add(id);
        const okay=block(f.body.body,new Set(f.params.map(p=>p.name)));active.delete(id);if(okay)verified.add(id);return okay;}
      return {expr,all:()=>[...getters].every(([k])=>check(k,true))&&[...methods].every(([k])=>check(k,false))};
    }
    const a=context(true),b=context(false);if(!a.all()||!b.all())return false;
    function template(o,vue,ctx){const p=one(o,'template')?.value;
      if(!t.isTemplateLiteral(p)||p.expressions.length)return false;
      const text=p.quasis[0].value.cooked,errors=[],tree=dom.parse(text,{onError:e=>errors.push(e)});if(errors.length)return false;
      const expression=text=>{try{return ctx.expr(parser.parseExpression(text),new Set(),true);}catch{return false;}};
      const emit=text=>{try{const n=parser.parseExpression(text);return t.isCallExpression(n)&&t.isIdentifier(n.callee,{name:vue?'$emit':'fire'})
        &&n.arguments.length===1&&t.isStringLiteral(n.arguments[0])&&n.arguments[0].value==='click';}catch{return false;}};
      let okay=true;function visit(n){
        if(n.type===1){if(!allowedHtml.has(n.tag)||n.tag==='slot')okay=false;
          for(const p of n.props){const name=p.type===6?p.name:p.arg?.content;
            if(['ref','key','tabindex','contenteditable','autofocus','draggable','scroll','scroll-top','scroll-left'].includes(name))okay=false;
            if(p.type===7){if(!vue||!['bind','on'].includes(p.name)||!p.arg?.isStatic||p.modifiers.length)okay=false;
              else if(p.name==='on'){if(p.arg.content!=='click'||!emit(p.exp?.content??''))okay=false;}
              else if(p.arg.content==='class'){
                try{const x=parser.parseExpression(p.exp?.content??'');
                  if(t.isObjectExpression(x)){if(!x.properties.every(q=>t.isObjectProperty(q)&&!q.computed&&literal(q.key)||t.isObjectProperty(q)&&!q.computed&&t.isIdentifier(q.key)))okay=false;
                    if(!x.properties.every(q=>expression(require('@babel/generator').default(q.value).code)))okay=false;
                  }else if(!expression(p.exp?.content??''))okay=false;
                }catch{okay=false;}
              }else if(!expression(p.exp?.content??''))okay=false;
            }else if(!vue&&p.name.startsWith('on-')){if(p.name!=='on-click'||!emit(p.value?.content??''))okay=false;}
            else if(!vue&&p.name==='s-class'){
              const val=p.value?.content??'';
              if(val.includes('{')){if(!/^\s*\{\{[\s\S]*\}\}\s*$|^\s*\{=[\s\S]*=\}\s*$/.test(val))okay=false;}
              else for(const pair of val.split(',')){const m=/^\s*[A-Za-z_-][\w-]*\s*:\s*([\s\S]+)$/.exec(pair);if(!m||!expression(m[1]))okay=false;}
            }else if(p.type===6&&(/^(?:s-|v-|@|:)/.test(p.name)||p.name==='style'&&/(?:overflow|animation|scroll|position)\s*:/.test(p.value?.content??'')))okay=false;
            if(p.type===6){for(const m of (p.value?.content??'').matchAll(/\{\{([\s\S]*?)\}\}|\{=([\s\S]*?)=\}/g))if(!expression(m[1]??m[2]))okay=false;}
          }
        }else if(n.type===5&&!expression(n.content.content))okay=false;
        for(const c of n.children??[])visit(c);
      }visit(tree);return okay;
    }
    return template(s,true,a)&&template(d,false,b)&&noScrollableOrAnimatedCss(s,true)&&noScrollableOrAnimatedCss(d,false);
  }
  try{
    const sd=parse(source),td=parse(code);if(sd.errors.length||td.errors.length||!sd.descriptor.script||!td.descriptor.script)return [];
    const sa=parser.parse(sd.descriptor.script.content,{sourceType:'unambiguous'}),ta=parser.parse(td.descriptor.script.content,{sourceType:'unambiguous'});
    let globalOkay=true;
    for(const ast of [sa,ta])traverse(ast,{
      Scope(p){if(['Math','String','Number','Boolean','Object','Array'].some(n=>p.scope.hasOwnBinding(n)))globalOkay=false;},
      ReferencedIdentifier(p){if(p.node.name==='Math'){
        const q=p.parentPath;if(!q.isMemberExpression()||q.node.computed||q.node.object!==p.node
          ||!q.parentPath.isCallExpression()||q.parentPath.node.callee!==q.node)globalOkay=false;
      }},
      MemberExpression(p){const n=p.node,part=n.computed?t.isStringLiteral(n.property)&&n.property.value:n.property.name;
        if(part==='Math'&&t.isIdentifier(n.object)&&['window','globalThis','self','global'].includes(n.object.name))globalOkay=false;
        if(['$refs','$children','$el','$vnode'].includes(part)||t.isThisExpression(n.object)&&n.computed)globalOkay=false;},
      Identifier(p){if(p.isReferencedIdentifier()&&['document','window','globalThis','self','global'].includes(p.node.name))globalOkay=false;}
    });
    if(!globalOkay||!nativeNamespace(ta))return [];
    const sr=sourceParent(sa),tr=parentOf(ta);if(!safe(sr)||!safe(tr))return [];
    const queue=[[sr,tr]],seen=new Set(),perTag=new Map();
    while(queue.length){const [s,d]=queue.shift();if(seen.has(d))continue;seen.add(d);
      const registry=one(s,'components')?.value;if(!safe(registry))continue;
      for(const p of registry.properties){const name=tag(key(p)),a=registered(sa,s,name,false),b=registered(ta,d,name,true);
        if(a&&b){perTag.set(name,(perTag.get(name)??true)&&closedPair(a.object,b.object));queue.push([a.object,b.object]);}
      }
    }
    for(const [text,vue] of [[source,true],[code,false]])for(const region of templateRegions(text,require,vue)){
      const ast=dom.parse(region.text,{onError(){globalOkay=false;}});function inspect(n){
        if(n.type===1&&perTag.has(n.tag)&&n.props.some(p=>
          p.type===6&&['ref','tabindex','contenteditable','autofocus','draggable','class','style'].includes(p.name)
          ||p.type===7&&p.name==='bind'&&p.arg?.isStatic&&['ref','tabindex','contenteditable','autofocus','draggable','class','style'].includes(p.arg.content)))perTag.set(n.tag,false);
        for(const c of n.children??[])inspect(c);
      }inspect(ast);
    }
    if(!globalOkay)return [];
    const proposed=proposedComponentLoopPlacementEdits(source,code,require),accepted=[];
    for(let i=0;i<proposed.length;){const group=[proposed[i++]];if(i<proposed.length)group.push(proposed[i++]);
      if(i<proposed.length&&proposed[i].rule==='source_loop_key_carried_by_native_trackby_v22')group.push(proposed[i++]);
      if(group.length<2||group[0].replacement!==''||group[0].start===group[0].end
        ||!code.slice(group[0].start,group[0].end).startsWith('s-for=')
        ||group[1].start!==group[1].end||!group[1].replacement.startsWith(' s-for='))return [];
      const insertion=group.find(e=>e.start===e.end&&e.replacement.startsWith(' s-for='));if(!insertion)continue;
      const prefix=code.slice(Math.max(0,insertion.start-100),insertion.start),m=/<([A-Za-z][\w-]*)$/.exec(prefix);
      if(!m||perTag.get(m[1])!==true)continue;
      accepted.push(...group.map(e=>({...e,rule:e.rule.replace('_v22','_stateless_v26')})));
    }
    return accepted;
  }catch{return [];}
}


