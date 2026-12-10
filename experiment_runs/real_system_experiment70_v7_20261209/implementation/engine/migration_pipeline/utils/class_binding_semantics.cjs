/* Class-only contracts: inspect full attribute expressions, never San's prefix parse.
 * No component-name rules. Edits require source registry/path/scope/static/token/condition proof.
 */
'use strict';
const fs=require('fs'),parser=require('@babel/parser'),t=require('@babel/types'),traverse=require('@babel/traverse').default;
const generate=require('@babel/generator').default,dom=require('@vue/compiler-dom');
const {key,component,parentOf}=require('./inline_identifier_recovery.cjs');
const one=(o,k)=>{const ps=o?.properties?.filter(p=>key(p)===k)||[];return ps.length===1?ps[0]:null;};
// Source locations and original JS quote spelling are not expression semantics.
// Canonicalize only parser metadata; never discard operators, keys or operands.
function canonicalNode(n){return Array.isArray(n)?n.map(canonicalNode):n&&typeof n==='object'?Object.fromEntries(Object.entries(n)
 .filter(([k])=>!['loc','start','end','extra','leadingComments','trailingComments','innerComments'].includes(k))
 .map(([k,v])=>[k,canonicalNode(v)])):n;}
const print=n=>generate(canonicalNode(n),{compact:true,comments:false,jsescOption:{quotes:'single'}}).code;
const expr=s=>parser.parseExpression(s),same=(a,b)=>print(a)===print(b),elements=n=>(n.children||[]).filter(c=>c.type===1);
// Shared with the native serializer: finite ordered branches, <=16 leaves.
// A class proof must accept exactly the form emitted by a source-proven repair,
// not merely detect the old syntax and then reject the repaired representation.
function pureClassRead(n,names){
 if(!n)return false;
 const denied=new Set(['__proto__','prototype','constructor']);
 if(t.isIdentifier(n))return names.has(n.name)&&!denied.has(n.name);
 if(t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n))return true;
 if(t.isMemberExpression(n)&&!n.optional)return pureClassRead(n.object,names)&&
  (n.computed?(t.isStringLiteral(n.property)||t.isNumericLiteral(n.property))&&!denied.has(String(n.property.value)):t.isIdentifier(n.property)&&!denied.has(n.property.name));
 if(t.isUnaryExpression(n)&&['!','+','-'].includes(n.operator))return pureClassRead(n.argument,names);
 if(t.isBinaryExpression(n)&&['+','-','*','/','%','==','!=','===','!==','<','>','<=','>='].includes(n.operator))return pureClassRead(n.left,names)&&pureClassRead(n.right,names);
 if(t.isLogicalExpression(n)&&['&&','||'].includes(n.operator))return pureClassRead(n.left,names)&&pureClassRead(n.right,names);
 if(t.isConditionalExpression(n))return pureClassRead(n.test,names)&&pureClassRead(n.consequent,names)&&pureClassRead(n.alternate,names);
 return false;
}
function finiteLeaves(n){return n.text!==undefined?1:finiteLeaves(n.yes)+finiteLeaves(n.no);}
function finiteClass(n,names,limit={count:0}){
 if(++limit.count>160)return null;
 if(t.isStringLiteral(n)&&/^[\w\- \t\r\n]*$/.test(n.value))return {text:n.value};
 if(t.isArrayExpression(n)&&n.elements.length<=8&&n.elements.every(e=>e&&!t.isSpreadElement(e))){
  let result={text:''};
  const join=(a,b)=>a.text!==undefined?(b.text!==undefined?{text:[a.text.trim(),b.text.trim()].filter(Boolean).join(' ')}:
   {test:b.test,yes:join(a,b.yes),no:join(a,b.no)}):{test:a.test,yes:join(a.yes,b),no:join(a.no,b)};
  for(const item of n.elements){const next=finiteClass(item,names,limit);
   if(!next||finiteLeaves(result)*finiteLeaves(next)>16)return null;result=join(result,next);}
  return result;
 }
 if(t.isConditionalExpression(n)&&pureClassRead(n.test,names)){
  const yes=finiteClass(n.consequent,names,limit),no=finiteClass(n.alternate,names,limit);
  return yes&&no?{test:n.test,yes,no}:null;
 }
 if(t.isBinaryExpression(n,{operator:'+'})){
  const a=finiteClass(n.left,names,limit),b=finiteClass(n.right,names,limit);
  if(!a||!b||finiteLeaves(a)*finiteLeaves(b)>16)return null;
  const join=(x,y)=>x.text!==undefined?(y.text!==undefined?{text:x.text+y.text}:{test:y.test,yes:join(x,y.yes),no:join(x,y.no)}):
   {test:x.test,yes:join(x.yes,y),no:join(x.no,y)};
  return join(a,b);
 }
 if(t.isObjectExpression(n)&&n.properties.length&&n.properties.length<=4){
  const seen=new Set(),terms=[];
  for(const p of n.properties){const name=key(p);
   if(!t.isObjectProperty(p)||!name||seen.has(name)||['__proto__','prototype','constructor'].includes(name)
    ||!/^[-\w]+(?: [-\w]+)*$/.test(name)||!pureClassRead(p.value,names))return null;
   seen.add(name);terms.push(t.conditionalExpression(p.value,t.stringLiteral(name+' '),t.stringLiteral('')));
  }
  return finiteClass(terms.reduce((a,b)=>t.binaryExpression('+',a,b),t.stringLiteral('')),names,limit);
 }
 return null;
}
function equivalentFiniteClass(a,b,canonical=print){
 if(!a||!b)return false;
 if(a.text!==undefined||b.text!==undefined)return a.text!==undefined&&b.text!==undefined&&a.text.trim()===b.text.trim();
 return canonical(a.test)===canonical(b.test)&&equivalentFiniteClass(a.yes,b.yes,canonical)&&equivalentFiniteClass(a.no,b.no,canonical);
}
const shape=(a,b)=>elements(a).length===elements(b).length&&elements(a).every((n,i)=>n.tag===elements(b)[i].tag&&shape(n,elements(b)[i]));
const tag=s=>s.replace(/([a-z\d])([A-Z])/g,'$1-$2').toLowerCase();
const attr=(n,name)=>{const p=n.props.filter(p=>p.type===6&&p.name===name);return p.length===1?p[0]:null;};
const bind=n=>{const p=n.props.filter(p=>p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.arg.content==='class'&&!p.modifiers.length);return p.length===1?p[0].exp?.content:null;};
// Vue merges duplicate static/dynamic class contributions in attribute order.
// Class token order can be observed by application code and CSS selectors;
// emit the matching bytes instead of weakening the DOM comparison policy.
function sourceClassExpression(node,dynamic,staticText){
 const fixed=attr(node,'class');
 if(!fixed)return dynamic;
 const bound=node.props.find(p=>p.type===7&&p.name==='bind'&&p.arg?.content==='class');
 return t.arrayExpression(fixed.loc.start.offset<bound.loc.start.offset?
  [t.stringLiteral(staticText),dynamic]:[dynamic,t.stringLiteral(staticText)]);
}
const parseTemplate=text=>{const errors=[];return {text,ast:dom.parse(text,{onError:e=>errors.push(e)}),errors};};
function sourceParent(ast){const found=[];traverse(ast,{
 ExportDefaultDeclaration(p){if(p.parentPath.isProgram())found.push(p.node.declaration);},
 AssignmentExpression(p){const n=p.node;if(p.parentPath.parentPath?.isProgram()&&n.operator==='='&&t.isMemberExpression(n.left)
  &&!n.left.computed&&n.left.object.name==='module'&&n.left.property.name==='exports')found.push(n.right);}
});return found.length===1&&t.isObjectExpression(found[0])?found[0]:null;}
function chunks(text){
 const out=[];let at=0;
 while(at<text.length){const start=text.indexOf('{{',at);if(start<0){out.push({text:text.slice(at)});break;}
  if(start>at)out.push({text:text.slice(at,start)});
  let depth=0,quote=null,end=-1;
  for(let i=start+2;i<text.length;i++){
   const c=text[i];if(quote){if(c==='\\'){i++;continue;}if(c===quote)quote=null;continue;}
   if(['"',"'",'`'].includes(c)){quote=c;continue;}
   if(c==='{' )depth++;else if(c==='}'){
    if(!depth&&text[i+1]==='}'){end=i;break;}depth--;
   }
   if(depth<0)return null;
  }
  if(end<0)return null;out.push({expression:text.slice(start+2,end).trim()});at=end+2;
 }return out;
}
function objectForm(text){
 try{const n=expr(text);return t.isObjectExpression(n)?n:null;}catch(_){
  try{const n=expr('({'+text+'})');return t.isObjectExpression(n)&&n.properties.length?n:null;}catch(_e){return null;}
 }
}
function fields(o,vue){const result=new Set();
 for(const name of [vue?'props':'dataTypes','computed']){const n=one(o,name)?.value;
  if(t.isObjectExpression(n))n.properties.forEach(p=>{if(key(p))result.add(key(p));});
  if(t.isArrayExpression(n))n.elements.forEach(p=>{if(t.isStringLiteral(p))result.add(p.value);});
 }
 const fn=one(o,vue?'data':'initData');
 if(t.isObjectMethod(fn))for(const s of fn.body.body)if(t.isReturnStatement(s)&&t.isObjectExpression(s.argument))s.argument.properties.forEach(p=>{if(key(p))result.add(key(p));});
 return result;
}
function scope(n,vue){const rows=[];let aliases=[];
 for(const name of ['for','if','else-if','else']){
  const ps=n.props.filter(p=>vue?p.type===7&&p.name===name:p.type===6&&p.name==='s-'+name);
  if(ps.length>1)return null;if(!ps.length)continue;
  const value=vue?ps[0].exp?.content:ps[0].value?.content;
  if(name==='else'){rows.push([name]);continue;}
  if(!value)return null;
  if(name==='for'){
   const m=/^\s*\(?\s*([\w$]+)(?:\s*,\s*([\w$]+))?\s*\)?\s+in\s+([\w$.]+)(?:\s+trackby\s+[\w$.]+)?\s*$/.exec(value);
   if(!m)return null;aliases=[m[1],m[2]].filter(Boolean);rows.push([name,...aliases,m[3]]);
  }else{try{rows.push([name,print(expr(value))]);}catch(_){return null;}}
 }return {signature:JSON.stringify(rows),aliases};
}
function sourceMap(node,allowed){
 if(!t.isObjectExpression(node)||!node.properties.length)return null;
 const seen=new Set(),terms=[];
 for(const p of node.properties){const name=key(p);
  if(!t.isObjectProperty(p)||p.computed||!name||seen.has(name)||['__proto__','constructor','prototype'].includes(name)
   ||!/^[-_a-zA-Z][\w-]*(?:\s+[-_a-zA-Z][\w-]*)*$/.test(name))return null;
  seen.add(name);
  // Positive San-compatible grammar, rather than a JavaScript blacklist (which
  // would accidentally admit optional calls, template literals or **).
  function safe(n){
   if(t.isIdentifier(n))return allowed.has(n.name)||n.name==='undefined';
   if(t.isStringLiteral(n)||t.isNumericLiteral(n)||t.isBooleanLiteral(n)||t.isNullLiteral(n))return true;
   if(t.isMemberExpression(n)&&!n.optional)return safe(n.object)&&
    (n.computed?(t.isStringLiteral(n.property)||t.isNumericLiteral(n.property)):t.isIdentifier(n.property));
   if(t.isUnaryExpression(n)&&['!','+','-'].includes(n.operator))return safe(n.argument);
   if(t.isBinaryExpression(n)&&['+','-','*','/','%','==','!=','===','!==','<','>','<=','>='].includes(n.operator))return safe(n.left)&&safe(n.right);
   if(t.isLogicalExpression(n)&&['&&','||'].includes(n.operator))return safe(n.left)&&safe(n.right);
   if(t.isConditionalExpression(n))return safe(n.test)&&safe(n.consequent)&&safe(n.alternate);
   return false;
  }
  if(!safe(p.value))return null;terms.push({name:name.replace(/\s+/g,' '),condition:print(p.value)});
 }return terms;
}
function signature(parts){
 const statics=[],terms=[];let safe=true,lastToken=false;
 // Token boundaries matter: base{{flag?'active':''}} is baseactive,
 // not the two classes base/active. Empty ternaries cannot add a delimiter.
 function segment(value,optional){
  if(!value)return;if(lastToken&&!/^\s/.test(value))safe=false;
  lastToken=/\S$/.test(value)||(optional&&lastToken);
 }
 function literal(value){segment(value,false);statics.push(...value.split(/\s+/).filter(Boolean));}
 function visit(n){
  if(t.isStringLiteral(n))return literal(n.value);
  if(t.isBinaryExpression(n,{operator:'+'})){visit(n.left);visit(n.right);return;}
  if(t.isConditionalExpression(n)&&t.isStringLiteral(n.consequent)&&t.isStringLiteral(n.alternate,{value:''})){
   // Check boundaries against the ORIGINAL bytes first. Whitespace inside the
   // optional string is a valid separator, but must not hide baseactive merges.
   segment(n.consequent.value,true);terms.push({name:n.consequent.value.trim().replace(/\s+/g,' '),condition:print(n.test)});return;
  }
  // A generated whole-string branch may repeat the same static prefix in both
  // arms: flag ? 'tile picked' : 'tile'. Prove only the common prefix plus the
  // exact positive source condition/token suffix. Do not rewrite the attribute,
  // reorder classes, admit a different fallback, or hide adjacent token merges.
  if(t.isConditionalExpression(n)&&t.isStringLiteral(n.consequent)&&t.isStringLiteral(n.alternate)){
   const base=n.alternate.value,yes=n.consequent.value;
   if(base&&base.trim()===base&&yes.startsWith(base)){
    const suffix=yes.slice(base.length);
    if(/^[\t\n\f\r ]+\S/.test(suffix)){
     literal(base);terms.push({name:suffix.trim().replace(/\s+/g,' '),condition:print(n.test)});
     // The fallback still ends in a token, even if the positive arm has trailing
     // whitespace. Keep that path live when checking the following segment.
     lastToken=/\S$/.test(yes)||/\S$/.test(base);return;
    }
   }
  }safe=false;
 }
 for(const p of parts||[]){if(p.text!==undefined)literal(p.text);else try{visit(expr(p.expression));}catch(_){safe=false;}}
 return safe?{statics,terms}:null;
}
function analyze(input){
 const code=input.code,findings=[],reviews=[],changes=[],proofs=[],mapped_bindings=[],edits=[];
 const none={code,findings,reviews,changes,proofs,mapped_bindings,boundary:'No class attribute candidate in source or target; JavaScript syntax remains the compiler contract.'};
 if(!/(?:^|[^\w-])(?:class|:class|v-bind:class)\s*=/.test(code+'\n'+(input.vue||'')))return none;
 const script=/<script\b[^>]*>([\s\S]*?)<\/script\s*>/i.exec(code),outer=/<template\b[^>]*>([\s\S]*?)<\/template\s*>/i.exec(code);
 const scopes=[];let ast=null,targetParent=null,sourceRoot=null,sourceAst=null;
 const helperInsertions=new Map();
 if(script){ast=parser.parse(script[1],{sourceType:'unambiguous'});targetParent=parentOf(ast);}
 if(input.vue){const block=/<script\b[^>]*>([\s\S]*?)<\/script\s*>/i.exec(input.vue);
  if(block){sourceAst=parser.parse(block[1],{sourceType:'unambiguous'});sourceRoot=sourceParent(sourceAst);}}
 const opaque=o=>!o||one(o,'mixins')||one(o,'extends')||o.properties.some(p=>!key(p));
 const sourceOuter=input.vue&&/<template\b[^>]*>([\s\S]*?)<\/template\s*>/i.exec(input.vue);
 if(outer)scopes.push({id:'template',text:outer[1],offset:outer.index+outer[0].indexOf('>')+1,
  sourceText:sourceOuter&&!opaque(sourceRoot)?sourceOuter[1]:null,source:sourceRoot,target:targetParent});
 const inline=[];
 if(ast)traverse(ast,{CallExpression(p){if(!component(p.node))return;
  const o=p.node.arguments[0],value=one(o,'template')?.value;
  const text=t.isTemplateLiteral(value)&&!value.expressions.length?value.quasis[0].value.cooked:t.isStringLiteral(value)?value.value:null;
  if(typeof text!=='string')return;
  const raw=script[1].slice(value.start+1,value.end-1);
   const row={id:'script.'+(p.parentPath.isVariableDeclarator()?p.parentPath.node.id.name:'parent')+'.template',
   text,offset:script.index+script[0].indexOf('>')+1+value.start+1,editable:raw===text,target:o,declaration:p.parentPath.isVariableDeclarator()?p.parentPath:null};
  scopes.push(row);inline.push(row);
 }});
 const a=one(sourceRoot,'components')?.value,b=one(targetParent,'components')?.value;
 if(sourceAst&&t.isObjectExpression(a)&&t.isObjectExpression(b)&&!opaque(sourceRoot)&&!opaque(targetParent)){
  for(const row of inline){if(!row.declaration)continue;const id=row.declaration.node.id.name;
   const regs=b.properties.filter(p=>t.isIdentifier(p.value,{name:id}));if(regs.length!==1||!key(regs[0]))continue;
   const refs=a.properties.filter(p=>key(p)&&tag(key(p))===tag(key(regs[0])));if(refs.length!==1||!t.isIdentifier(refs[0].value))continue;
   const binding=row.declaration.scope.getBinding(id);if(!binding?.constant||binding.referencePaths.some(p=>p.node!==regs[0].value))continue;
   const declarations=[];traverse(sourceAst,{VariableDeclarator(p){if(t.isIdentifier(p.node.id,{name:refs[0].value.name})&&t.isObjectExpression(p.node.init))declarations.push(p);}});
   if(declarations.length!==1)continue;const src=declarations[0],srcBinding=src.scope.getBinding(src.node.id.name);
   if(!srcBinding?.constant||srcBinding.referencePaths.some(p=>p.node!==refs[0].value)||opaque(src.node.init))continue;
   const tpl=one(src.node.init,'template')?.value;
   if(t.isTemplateLiteral(tpl)&&!tpl.expressions.length)row.sourceText=tpl.quasis[0].value.cooked;
   else if(t.isStringLiteral(tpl))row.sourceText=tpl.value;
   row.source=src.node.init;
  }
 }
 function finding(code,location,message){if(!findings.some(f=>f.code===code&&f.location===location))findings.push({code,location,message});}
 for(const row of scopes){const target=parseTemplate(row.text);const source=row.sourceText&&parseTemplate(row.sourceText);
  function inspect(n,path){
   if(n.type===1)for(const p of n.props)if(p.type===6&&p.name==='class'&&p.value){
    for(const part of chunks(p.value.content)||[])if(part.expression&&objectForm(part.expression)){
     finding('invalid_object_class_binding',row.id+path+'@class','Class interpolation contains an object/map, including bare key:value syntax; San may silently parse only its first literal. Use complete conditional string expressions.');
    }
   }elements(n).forEach((c,i)=>inspect(c,path+'/'+c.tag+'['+i+']'));
  }inspect(target.ast,'');
  if(!source||source.errors.length||target.errors.length||!shape(source.ast,target.ast)||opaque(row.source)||opaque(row.target))continue;
  const knownSource=fields(row.source,true),knownTarget=fields(row.target,false),checkedHelpers=new Set();
  function pair(s,n,path,aliases,valid){
   const ss=scope(s,true),ns=scope(n,false);valid=valid&&!!ss&&!!ns&&ss.signature===ns.signature;
   const local=[...aliases,...(ns?.aliases||[])];
   if(valid){let binding=bind(s);const attrs=n.props.filter(p=>p.type===6&&p.name==='class'),sourceStatic=attr(s,'class')?.value?.content||'';
    // s-class is not a San class directive. It can survive compilation while
    // silently dropping the Source's actual class values. A source-owned
    // finite map/string is emitted physically. Dynamic array members use the
    // same recursive string/array/object normalization as Vue, with every
    // reactive operand passed explicitly by the existing San template.
    const ignored=n.props.filter(p=>p.type===6&&p.name==='s-class');
    const sourceHasSClass=s.props.some(p=>p.type===6&&p.name==='s-class'||p.type===7&&p.name==='bind'&&p.arg?.content==='s-class');
    const helperName='__sourceClassValue_'+require('crypto').createHash('sha256').update((input.vue||'')+'\0'+row.id+path).digest('hex').slice(0,16);
    const existingHelper=one(row.target,helperName);
    if(binding&&!sourceHasSClass&&ignored.length)finding('source_class_binding_not_landed',row.id+path+'@class',
     'The target uses ignored s-class instead of a real San class binding; unsupported Source expressions must remain diagnostic.');
    if(binding&&!sourceHasSClass&&(ignored.length||existingHelper))try{
     checkedHelpers.add(helperName);
     const location=row.id+path+'@class',src=expr(binding),allowed=new Set([...knownSource].filter(v=>knownTarget.has(v)));
     local.forEach(v=>allowed.add(v));
     const finite=finiteClass(src,allowed),emit=n=>n.text!==undefined?t.stringLiteral(n.text.trim()):t.conditionalExpression(t.cloneNode(n.test,true),emit(n.yes),emit(n.no));
     const joined=finite&&finiteClass(sourceClassExpression(s,src,sourceStatic),allowed);
     const ordinary=n=>t.isIdentifier(n)?allowed.has(n.name)&&!['__proto__','constructor','prototype'].includes(n.name)
      :t.isMemberExpression(n)&&!n.optional&&!n.computed&&t.isIdentifier(n.property)
       &&!['__proto__','constructor','prototype'].includes(n.property.name)&&ordinary(n.object);
     const array=n=>t.isStringLiteral(n)||ordinary(n)||t.isArrayExpression(n)&&n.elements.every(v=>v&&!t.isSpreadElement(v)&&array(v));
     const dynamic=!joined&&t.isArrayExpression(src)&&array(src);
     let expression=joined?print(emit(joined)):null,helper=null,previousHelper=null;
     if(dynamic){
      // Vue's normalizeClass semantics: recursively flatten arrays, enumerate
      // truthy object keys, and trim the combined string. Plain interpolation
      // or Array.join would turn objects into [object Object] instead.
      const prefix=helperName+`(value){function normalize(value){let res='';if(typeof value==='string')res=value;else if(Array.isArray(value)){for(let i=0;i<value.length;i++){const next=normalize(value[i]);if(next)res+=next+' ';}}else if(value&&typeof value==='object'){for(const name in value){if(value[name])res+=name+' ';}}return res.trim();}return normalize([`,
       fixed=attr(s,'class'),bound=s.props.find(p=>p.type===7&&p.name==='bind'&&p.arg?.content==='class'),
       literal=JSON.stringify(sourceStatic).replace(/</g,'\\u003c'),dynamicFirst=fixed&&bound&&fixed.loc.start.offset>bound.loc.start.offset;
      previousHelper=prefix+literal+`,value]);}`;
      helper=dynamicFirst?prefix+'value,'+literal+']);}':previousHelper;
      let nativeUnsafe=false;
      for(const tree of [ast,sourceAst])traverse(tree,{Scope(p){if(p.scope.hasOwnBinding('Array'))nativeUnsafe=true;},AssignmentExpression(p){let v=p.node.left;while(t.isMemberExpression(v))v=v.object;
       if(t.isIdentifier(v)&&['Array','globalThis','window','self'].includes(v.name))nativeUnsafe=true;},UpdateExpression(p){let v=p.node.argument;while(t.isMemberExpression(v))v=v.object;
       if(t.isIdentifier(v)&&['Array','globalThis','window','self'].includes(v.name))nativeUnsafe=true;}});
      if(nativeUnsafe)throw Error('class_normalizer_native_binding_unproven');
      if((input.vue||'').includes(helperName))throw Error('class_normalizer_source_namespace');
      expression=helperName+'('+print(src)+')';
     }
     if(!expression||attrs.length>1||ignored.length>1||!row.target)throw Error('ignored_class_source_grammar_unproven');
     const replacement='class="{{'+expression+'}}"';
     if(expression.includes('"')||expression.includes('<')||expression.includes('&'))throw Error('class_attribute_quote_unproven');
     if(existingHelper){
      const expected=parser.parseExpression('({'+helper+'})').properties[0];
      const previous=previousHelper&&parser.parseExpression('({'+previousHelper+'})').properties[0];
      if(helper&&previousHelper!==helper&&previous&&t.isObjectMethod(existingHelper)
        &&print(existingHelper)===print(previous)&&!ignored.length&&attrs.length===1
        &&attrs[0].loc.source===replacement&&row.editable!==false){
       const base=script.index+script[0].indexOf('>')+1;
       edits.push({start:base+existingHelper.start,end:base+existingHelper.end,text:helper});
       finding('source_class_binding_not_landed',location,'The exact old generated helper uses static-first merging, unlike the Source attribute order.');
       changes.push('source_recursive_class_attribute_order_restored');
       proofs.push({location,proof:'complete_previous_generated_helper_and_source_attribute_order',business_methods_changed:false});
       binding=null;
      }else
      if(!helper||!t.isObjectMethod(existingHelper)||print(existingHelper)!==print(expected)
        ||ignored.length||attrs.length!==1||attrs[0].loc.source!==replacement){
       finding('source_class_binding_not_landed',location,'Source-owned class normalizer, call operands or placement changed; exact regeneration is required.');
       binding=null;
      }else{mapped_bindings.push(location);proofs.push({location,proof:'fresh_source_owned_recursive_class_normalizer',reactive_operands_explicit:true});binding=null;}
     }else if(ignored.length===1){
      finding('source_class_binding_not_landed',location,'The target uses ignored s-class instead of a real San class binding.');
      if(row.editable===false)throw Error('ignored_class_template_literal_spelling');
      const current=attrs[0],currentValue=current?.value?.content??'';
      const parts=chunks(currentValue);
      const right=parts?.map(p=>p.text!==undefined?t.stringLiteral(p.text):expr(p.expression)).reduce((a,b)=>t.binaryExpression('+',a,b),t.stringLiteral(''));
      const already=joined&&right&&equivalentFiniteClass(joined,finiteClass(right,allowed));
      const sourceLiterals=node=>t.isStringLiteral(node)?[node.value]:t.isArrayExpression(node)?node.elements.flatMap(sourceLiterals):[];
      const sourceStaticTokens=[sourceStatic,...sourceLiterals(src)].map(v=>v.trim()).filter(Boolean).join(' ');
      if(!already&&![sourceStatic.trim(),sourceStaticTokens].includes(currentValue.trim()))throw Error('ignored_class_unmatched_existing_tokens');
      const remove=ignored[0];edits.push({start:row.offset+remove.loc.start.offset,end:row.offset+remove.loc.end.offset,text:''});
      if(!already||current.loc.source!==replacement){
       if(current)edits.push({start:row.offset+current.loc.start.offset,end:row.offset+current.loc.end.offset,text:replacement});
       else edits.push({start:row.offset+remove.loc.start.offset,end:row.offset+remove.loc.start.offset,text:replacement});
       if(helper){
        const at=script.index+script[0].indexOf('>')+1+row.target.start+1;
        helperInsertions.set(at,(helperInsertions.get(at)||'')+helper+',');
       }
      }
      changes.push('source_owned_ignored_class_directive_v62');
      proofs.push({location,proof:dynamic?'source_owned_recursive_class_normalizer':'source_ordered_finite_class_string_leaves',
       registered_owner_and_scope_proven:true,reactive_operands_explicit:true,existing_business_methods_changed:false,dom_metric_filtering:false});
      binding=null;
     }
    }catch(e){reviews.push({location:row.id+path+'@class',reason:e.message});}
    // Restore only complete source-matched class reads, not arbitrary template
    // API stripping or a rewrite of unrelated tokens/conditions.
    if(binding&&attrs.length===1&&attrs[0].value&&row.editable!==false)try{
     const p=attrs[0],raw=p.value.loc.source,quote=raw[0],value=p.value.content,parts=chunks(value);
     const allowed=new Set([...knownSource].filter(name=>knownTarget.has(name)&&!local.includes(name)));
     const ordinary=name=>/^[A-Za-z][\w$]*$/.test(name)&&!['__proto__','constructor','prototype'].includes(name);
     let changed=false;
     const lower=node=>{
      if(!node||typeof node!=='object')return node;
      if(Array.isArray(node))return node.map(lower);
      if(t.isCallExpression(node)&&!node.optional&&t.isMemberExpression(node.callee)&&!node.callee.computed
       &&t.isIdentifier(node.callee.property,{name:'get'})&&t.isMemberExpression(node.callee.object)
       &&!node.callee.object.computed&&t.isThisExpression(node.callee.object.object)
       &&t.isIdentifier(node.callee.object.property,{name:'data'})&&node.arguments.length===1
       &&t.isStringLiteral(node.arguments[0])){
       const keys=node.arguments[0].value.split('.');
       if(!keys.every(ordinary)||!allowed.has(keys[0]))throw Error('unproven_class_read');
       changed=true;return keys.slice(1).reduce((n,k)=>t.memberExpression(n,t.identifier(k)),t.identifier(keys[0]));
      }
      const result={...node};for(const [k,v]of Object.entries(node))if(v&&typeof v==='object'
       &&!['loc','extra','comments'].includes(k))result[k]=lower(v);return result;
     };
     const transformed=parts?.map(part=>part.text!==undefined?part:{expression:print(lower(expr(part.expression)))});
     const sourceNode=expr(binding),right=transformed?.map(part=>part.text!==undefined?t.stringLiteral(part.text):expr(part.expression))
      .reduce((a,b)=>t.binaryExpression('+',a,b),t.stringLiteral(''));
     const left=sourceClassExpression(s,sourceNode,sourceStatic);
     let matches=changed&&right&&equivalentFiniteClass(finiteClass(left,new Set([...allowed,...local])),finiteClass(right,new Set([...allowed,...local])));
     if(!matches&&changed&&transformed){
      const terms=sourceMap(sourceNode,new Set([...allowed,...local]));
      matches=!!terms&&JSON.stringify(signature(transformed))===JSON.stringify({statics:sourceStatic.split(/\s+/).filter(Boolean),terms});
     }
     if(!matches&&changed&&transformed){
      const terms=transformed.filter(part=>part.expression!==undefined),literals=transformed.filter(part=>part.text!==undefined).map(part=>part.text).join('');
      const ref=n=>t.isIdentifier(n)&&allowed.has(n.name)||t.isMemberExpression(n)&&!n.computed&&!n.optional&&ordinary(n.property.name)&&ref(n.object);
      matches=ref(sourceNode)&&terms.length===1&&same(expr(terms[0].expression),sourceNode)
       &&literals.trim()===sourceStatic.trim()&&(!sourceStatic||/\s$/.test(literals));
     }
     let replacement=transformed?.map(part=>part.text!==undefined?part.text:'{{'+part.expression+'}}').join('');
     if(matches&&t.isObjectExpression(sourceNode)){
      const tree=finiteClass(left,new Set([...allowed,...local]));
      const emit=n=>n.text!==undefined?t.stringLiteral(n.text.trim()):t.conditionalExpression(t.cloneNode(n.test,true),emit(n.yes),emit(n.no));
      if(!tree)throw Error('unproven_source_class_tree');
      replacement='{{'+print(emit(tree))+'}}';
     }
     if(matches&&['"',"'"].includes(quote)&&raw.at(-1)===quote&&raw.slice(1,-1)===value
      &&!/[&\\]/.test(value)&&!replacement.includes(quote)){
      const start=row.offset+p.value.loc.start.offset+1;edits.push({start,end:start+value.length,text:replacement});
      finding('source_class_binding_not_landed',row.id+path+'@class',
       'Source class conditions and fields match, but the target template still calls the script-only data-store API.');
      changes.push('source_matched_class_data_store_reads_v21');
      proofs.push({location:row.id+path+'@class',proof:'full_source_class_conditions_tokens_and_owned_field_paths',
       unknown_calls_or_fields_accepted:false,public_methods_changed:false});
      binding=null;
     }
    }catch(_){/* Incomplete reads, classes or source/target scope proof stay diagnostic. */}

    // Duplicate attributes remain the existing source-template contract's job;
    // do not emit a second incompatible finding for its partial repairs.
    if(binding&&attrs.length<=1){
     let src;try{src=expr(binding);}catch(_){}
     // A string/member binding is not an object-map. Prove only its unchanged
     // expression and the literal token separator; do not certify arbitrary
     // runtime object/array normalization as equivalent.
     const refPath=n=>{if(t.isIdentifier(n))return [n.name];
      if(t.isMemberExpression(n)&&!n.computed&&!n.optional&&t.isIdentifier(n.property)){
       const base=refPath(n.object);return base?base.concat(n.property.name):null;
      }return null;};
     const ref=src&&refPath(src);
     if(ref?.length&&(knownSource.has(ref[0])&&knownTarget.has(ref[0])||local.includes(ref[0]))&&sourceStatic.trim()){
      const p=attrs.length===1?attrs[0]:null,value=p?.value?.content||'',parts=chunks(value);
      const segments=[];
      const flatten=node=>{
       if(t.isStringLiteral(node))segments.push({text:node.value});
       else if(t.isBinaryExpression(node,{operator:'+'})){flatten(node.left);flatten(node.right);}
       else segments.push({node});
      };
      for(const part of parts||[]){if(part.text!==undefined)segments.push(part);else try{flatten(expr(part.expression));}catch(_){segments.push({unknown:true});}}
      const tail=segments.at(-1),leading=segments.slice(0,-1);
      const onlyPrefix=leading.length&&leading.every(p=>p.text!==undefined),prefix=onlyPrefix?leading.map(p=>p.text).join(''):null;
      const exact=tail?.node&&same(tail.node,src);
      if(onlyPrefix&&exact&&prefix.trim()===sourceStatic.trim()){
       if(/\s$/.test(prefix))mapped_bindings.push(row.id+path+'@class');
       else{
        finding('source_class_binding_not_landed',row.id+path+'@class','Static and source-matched dynamic class tokens lack a separator.');
        const raw=p?.value?.loc.source||'',quote=raw[0];
        if(p?.value&&row.editable!==false&&['"',"'"].includes(quote)&&raw.at(-1)===quote
          &&raw.slice(1,-1)===value&&!/[&\\]/.test(value)){
         const start=row.offset+p.value.loc.start.offset+1,replacement=sourceStatic+' {{'+print(src)+'}}';
         if(!replacement.includes(quote)){
          edits.push({start,end:start+value.length,text:replacement});changes.push('restored_source_class_token_separator');
          proofs.push({location:row.id+path+'@class',source_expression_matched:true,
           proof:'literal_separator_only_runtime_dynamic_type_equivalence_not_proven'});
         }
        }
       }
      }else{
       reviews.push({location:row.id+path+'@class',reason:'Dynamic class shape outside separator proof; unchanged, not certified or relabelled as a definite mismatch.'});
      }
     }
     if(t.isObjectExpression(src)){
      const allowed=new Set([...knownSource].filter(n=>knownTarget.has(n)));local.forEach(n=>allowed.add(n));
      const terms=sourceMap(src,allowed),p=attrs.length===1?attrs[0]:null,value=p?.value?.content||'',parts=chunks(value),sig=parts&&signature(parts);
      const expected={statics:sourceStatic.split(/\s+/).filter(Boolean),terms};
      let finiteMatched=false;
      if(terms&&parts)try{
       const left=sourceClassExpression(s,src,sourceStatic);
       const right=parts.map(p=>p.text!==undefined?t.stringLiteral(p.text):expr(p.expression)).reduce((a,b)=>t.binaryExpression('+',a,b),t.stringLiteral(''));
       finiteMatched=equivalentFiniteClass(finiteClass(left,allowed),finiteClass(right,allowed));
      }catch(_){/* Full unmatched expressions retain the existing finding. */}
      if(terms&&(finiteMatched||sig&&JSON.stringify(sig)===JSON.stringify(expected))){
       mapped_bindings.push(row.id+path+'@class');
       // The tokens/conditions can be right while concatenation leaves extra
       // spaces in the real class attribute. Emit Source-ordered finite strings
       // physically; keep DOM comparison strict and scripts byte-for-byte.
       if(p?.value&&row.editable!==false)try{
        const raw=p.value.loc.source,quote=raw[0];
        const left=sourceClassExpression(s,src,sourceStatic);
        const tree=finiteClass(left,allowed);
        const emit=n=>n.text!==undefined?t.stringLiteral(n.text.trim()):t.conditionalExpression(t.cloneNode(n.test,true),emit(n.yes),emit(n.no));
        const replacement=tree?'{{'+print(emit(tree))+'}}':null;
        if(replacement&&replacement!==value&&['"',"'"].includes(quote)&&raw.at(-1)===quote
          &&raw.slice(1,-1)===value&&!/[&\\]/.test(value)&&!replacement.includes(quote)){
         const start=row.offset+p.value.loc.start.offset+1;
         edits.push({start,end:start+value.length,text:replacement});
         finding('source_class_binding_not_landed',row.id+path+'@class','Source class map conditions/tokens match, but target string whitespace is not Source-normalized.');
         changes.push('source_ordered_class_string_normalization_v33');
         proofs.push({location:row.id+path+'@class',proof:'source_ordered_finite_class_string_leaves',
           conditions_tokens_and_scope_proven:true,dom_metric_filtering:false,public_methods_changed:false});
        }
       }catch(_){/* Unknown finite source/target scope stays unchanged. */}
      }
      else{
       // Unsupported but syntactically string-valued source expressions are
       // explicitly reviewed, not claimed to be mapped or blindly rewritten.
       const malformed=(parts||[]).some(p=>p.expression&&objectForm(p.expression));
       if(terms||malformed)finding(terms?'source_class_binding_not_landed':'source_class_binding_unproven',row.id+path+'@class',
        terms?'Source conditional class tokens/conditions are not proven on the corresponding element.':'Source class map uses an unsupported condition, field or key; do not guess a rewrite.');
       const maps=(parts||[]).filter(p=>p.expression!==undefined),staticText=(parts||[]).filter(p=>p.text!==undefined).map(p=>p.text).join('').trim();
       const raw=p?.value?.loc.source||'',quote=raw[0],rawValue=raw.slice(1,-1);
       const node=maps.length===1&&objectForm(maps[0].expression);
       const missingMap=maps.length===0,matchedMap=node&&same(node,src);
       // Recover a fully finite but incorrect target condition only when its
       // complete class-token universe equals this source-owned map. Keep the
       // original independent tests: x>=0 and x<0 are NOT complements for NaN.
       let recoveredFinite=false;
       if(p?.value&&terms&&parts&&row.editable!==false&&['"',"'"].includes(quote)
           &&raw.at(-1)===quote&&rawValue===value&&!/[&\\]/.test(rawValue))try{
        const left=sourceClassExpression(s,src,sourceStatic);
        const right=parts.map(p=>p.text!==undefined?t.stringLiteral(p.text):expr(p.expression))
          .reduce((a,b)=>t.binaryExpression('+',a,b),t.stringLiteral(''));
        const a=finiteClass(left,allowed),b=finiteClass(right,allowed),tokens=tree=>{
         const set=new Set();const go=n=>{if(n.text!==undefined)n.text.trim().split(/\s+/).filter(Boolean).forEach(v=>set.add(v));
          else{go(n.yes);go(n.no);}};go(tree);return [...set].sort();};
        const tests=tree=>{const values=new Set();const go=n=>{if(n.text!==undefined)return;
          values.add(print(n.test));go(n.yes);go(n.no);};go(tree);return values;};
        const sourceTests=a&&tests(a),targetTests=b&&tests(b);
        if(a&&b&&targetTests.size&&[...targetTests].every(test=>sourceTests.has(test))
            &&JSON.stringify(tokens(a))===JSON.stringify(tokens(b))){
         const emit=n=>n.text!==undefined?t.stringLiteral(n.text.trim()):t.conditionalExpression(t.cloneNode(n.test,true),emit(n.yes),emit(n.no));
         const replacement='{{'+print(emit(a))+'}}';
         if(!replacement.includes(quote)){
          const start=row.offset+p.value.loc.start.offset+1;
          edits.push({start,end:start+rawValue.length,text:replacement});
          changes.push('restored_source_finite_conditional_class_map_v7');
          proofs.push({location:row.id+path+'@class',proof:'source_ordered_independent_conditions_and_exact_finite_tokens',
           source_conditions_not_collapsed_to_complements:true});recoveredFinite=true;
         }
        }
       }catch(_){/* Unknown calls, tokens, leaves or scopes remain diagnostic. */}
       if(!recoveredFinite&&p?.value&&terms&&(missingMap||matchedMap)&&staticText===sourceStatic.trim()&&row.editable!==false
        &&['"',"'"].includes(quote)&&raw.at(-1)===quote&&rawValue===value&&!/[&]|[\\]/.test(rawValue)){
        const literalQuote=quote==='"'?"'":'"';
        const safeValue=(sourceStatic?sourceStatic+' ':'')+terms.map(v=>'{{ '+v.condition+' ? '+literalQuote+v.name+literalQuote+' : '+literalQuote+literalQuote+' }}').join(' ');
        if(!safeValue.includes(quote)){
         const start=row.offset+p.value.loc.start.offset+1;
         edits.push({start,end:start+rawValue.length,text:safeValue});
         changes.push(missingMap?'restored_source_missing_conditional_class_map':'restored_source_conditional_class_map');
         proofs.push({location:row.id+path+'@class',tokens:terms.map(v=>v.name),
          source_expression_matched:!!matchedMap,source_missing_binding_recovered:missingMap,
          scope_fields_and_static_tokens_proven:true});
        }
       }else if(!recoveredFinite)reviews.push({location:row.id+path+'@class',reason:'No complete source/path/scope/static/condition proof; unchanged.'});
      }
     }
    }
   }const sa=elements(s),na=elements(n);sa.forEach((c,i)=>pair(c,na[i],path+'/'+c.tag+'['+i+']',local,valid));
  }
  const sa=elements(source.ast),na=elements(target.ast);sa.forEach((s,i)=>pair(s,na[i],'/'+s.tag+'['+i+']',[],true));
  for(const p of row.target.properties){const name=key(p);
   if(/^__sourceClassValue_[a-f0-9]{16}$/.test(name)&&!(input.vue||'').includes(name)&&!checkedHelpers.has(name))
    finding('source_class_binding_unproven',row.id+'@'+name,'Generated class helper no longer has a fresh matching Source owner/element/binding proof.');
  }
 }
 for(const [start,text] of helperInsertions)edits.push({start,end:start,text});
 edits.sort((a,b)=>b.start-a.start||b.end-a.end);for(let i=1;i<edits.length;i++)if(edits[i].end>edits[i-1].start)throw Error('Overlapping class edits');
 let next=code;if(input.repair)for(const e of edits)next=next.slice(0,e.start)+e.text+next.slice(e.end);
 return {code:next,findings,changes:input.repair?[...new Set(changes)]:[],proofs,reviews,mapped_bindings,
  boundary:'Literal-key maps and unchanged identifier/member class token separators; matching registry, DOM shape, loop/conditional scope, fields, static classes and conditions. Separator proof does not certify arbitrary runtime dynamic types. Unknown cases remain diagnostics.'};
}

module.exports={analyze,finiteClass,finiteLeaves,equivalentFiniteClass,pureClassRead};
if(require.main===module){try{process.stdout.write(JSON.stringify(analyze(JSON.parse(fs.readFileSync(0,'utf8')))));}
 catch(e){process.stdout.write(JSON.stringify({error:e.message}));}}
