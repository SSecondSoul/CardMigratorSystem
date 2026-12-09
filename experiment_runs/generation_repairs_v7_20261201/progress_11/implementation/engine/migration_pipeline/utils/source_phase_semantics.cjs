// Source-proven parent repairs only. This module parses code; it never runs it.
const parser = require('@babel/parser');
const generate = require('@babel/generator').default;
const {parse} = require('@vue/compiler-dom');
const {parse: parseSFC} = require('@vue/compiler-sfc');
const traverse = require('@babel/traverse').default;
const t = require('@babel/types');
const startupPhase = require('./startup_phase_semantics.cjs');
const preserveMethods = require('./method_interface_semantics.cjs');
const watchPersistence = require('./watch_persistence_semantics.cjs');
const sourceRecordUpdates = require('./source_record_update_semantics.cjs');
const sourceSharedSwaps = require('./source_shared_swap_semantics.cjs');
const sourceParentInitialization = require('./source_parent_initialization_semantics.cjs');
const sourceComputedCollections = require('./source_computed_collection_semantics.cjs');
const sourceFilterMethods = require('./source_filter_method_semantics.cjs');
const asyncAggregates = require('./source_async_aggregate_semantics.cjs');
const {effectiveSourceOptions} = require('./source_render_call_semantics.cjs');
const key = p => !p.computed && p.key && (p.key.name || p.key.value);
const one = (obj, name) => {
  const ps = obj?.properties?.filter(p => key(p) === name) || [];
  return ps.length === 1 ? ps[0] : null;
};
const method = n => n?.type === 'ObjectMethod' && !n.async && !n.generator && n.kind === 'method';
const clean = n => {
  if (Array.isArray(n)) return n.map(clean);
  if (!n || typeof n !== 'object') return n;
  return Object.fromEntries(Object.entries(n).filter(([k]) =>
    !['loc', 'start', 'end', 'extra', 'leadingComments', 'trailingComments', 'innerComments'].includes(k))
    .map(([k, v]) => [k, clean(v)]));
};
const canonical = n => generate(clean(n), {compact: true, comments: false, jsescOption: {minimal: true}}).code;
const same = (a, b) => canonical(a) === canonical(b);
const thisMember = (n, name) => n?.type === 'MemberExpression' && !n.computed
  && n.object.type === 'ThisExpression' && (!name || n.property.name === name);
const callName = stmt => stmt?.type === 'ExpressionStatement' && stmt.expression.type === 'CallExpression'
  && thisMember(stmt.expression.callee) && stmt.expression.callee.property.name;
const simpleCall = (stmt, parent) => {
  const name = callName(stmt), node = name && one(parent, name);
  return name && method(node) && !node.params.length && !stmt.expression.arguments.length;
};
function shadowsGlobals(ast) {
  let shadowed = false;
  traverse(ast, {Program(path) {
    shadowed = ['localStorage', 'JSON'].some(n => !!path.scope.getBinding(n));
    path.stop();
  }});
  return shadowed;
}

function sourceInfo(vue) {
  const {descriptor, errors} = parseSFC(vue);
  if (errors.length || !descriptor.script || !descriptor.template || descriptor.scriptSetup) return null;
  const ast = parser.parse(descriptor.script.content, {sourceType: 'unambiguous'});
  const exports = ast.program.body.flatMap(n => {
    if (n.type === 'ExportDefaultDeclaration') return [n.declaration];
    const e = n.type === 'ExpressionStatement' && n.expression;
    return e?.type === 'AssignmentExpression' && e.operator === '=' && e.left.type === 'MemberExpression'
      && !e.left.computed && e.left.object.name === 'module' && e.left.property.name === 'exports' ? [e.right] : [];
  });
  if (exports.length !== 1 || exports[0].type !== 'ObjectExpression') return null;
  const object = effectiveSourceOptions(exports[0]);
  if (!object) return null;
  // Spread/mixins/computed keys make the source options ambiguous.
  if (object.properties.some(p => !key(p)) || one(object, 'mixins') || one(object, 'extends')) return null;
  return {object, script: descriptor.script.content, template: descriptor.template.content, ast};
}

// Translate only this.<declared-state> reads. Method calls stay as calls.
function translated(node, names, methods) {
  const walk = (n, parent, field) => {
    if (!n || typeof n !== 'object') return n;
    if (Array.isArray(n)) return n.map(x => walk(x, parent, field));
    if (n.type === 'ThisExpression') throw new Error('Unsupported source this access');
    if (thisMember(n)) {
      const name = n.property.name;
      if (parent?.type === 'CallExpression' && field === 'callee' && methods.has(name)) return n;
      if (!names.has(name) || parent?.type === 'AssignmentExpression' || parent?.type === 'UpdateExpression')
        throw new Error('Unsupported state translation');
      return parser.parseExpression(`this.data.get(${JSON.stringify(name)})`);
    }
    const out = {...n};
    for (const [k, v] of Object.entries(n)) if (v && typeof v === 'object' && !['loc', 'extra', 'comments'].includes(k))
      out[k] = walk(v, n, k);
    return out;
  };
  return walk(node, null, '');
}

function loopNodes(template, source) {
  const root = parse(template); // Any template parse error refuses the repair.
  const rows = [];
  const visit = (n, loop) => {
    if (n.type === 1) {
      const attr = source ? n.props.find(p => p.type === 7 && p.name === 'for')
        : n.props.find(p => p.type === 6 && p.name === 's-for');
      if (attr) {
        const text = source ? attr.exp?.content : attr.value?.content;
        const match = /^\s*\(?\s*([\w$]+)(?:\s*,\s*[\w$]+)?\s*\)?\s+in\s+([\w$]+)(?:\s+trackby\s+[\w$.]+)?\s*$/.exec(text || '');
        loop = match ? {alias: match[1], collection: match[2]} : null;
      }
      for (const p of n.props) {
        if (source && p.type === 7 && p.name === 'on' && p.arg?.isStatic && !p.modifiers.length)
          rows.push({tag: n.tag, event: p.arg.content, expression: p.exp?.content, loop, attr: p});
        if (!source && p.type === 6 && p.name.startsWith('on-'))
          rows.push({tag: n.tag, event: p.name.slice(3), expression: p.value?.content, loop, attr: p});
      }
    }
    for (const child of n.children || []) visit(child, loop);
  };
  visit(root, null);
  return rows;
}

function repairPayload(ctx, src, methods, names) {
  const {input, parent, script, offset, edit, changes, sourceHandler} = ctx;
  const outer = /<template\b[^>]*>([\s\S]*?)<\/template\s*>/i.exec(input.code);
  if (!outer || methods?.type !== 'ObjectExpression') return;
  const sources = loopNodes(src.template, true), targets = loopNodes(outer[1], false);
  for (const source of sources) {
    const m = /^([\w$]+)\(([\w$]+)\)$/.exec(source.expression || '');
    if (!m || !source.loop || m[2] !== source.loop.alias) continue;
    const name = m[1], original = one(methods, name), current = one(parent, name);
    if (!method(original) || original.params.length !== 1 || original.params[0].name !== m[2]
        || !method(current) || current.params.length !== 1 || current.params[0].type !== 'Identifier') continue;
    const selected = targets.filter(b => b.tag === source.tag && b.event === source.event
      && b.expression === name && b.loop?.alias === source.loop.alias
      && b.loop?.collection === source.loop.collection);
    if (selected.length !== 1 || sources.filter(s => s.expression?.startsWith(name + '(')).length !== 1
        || targets.filter(s => s.expression === name || s.expression?.startsWith(name + '(')).length !== 1) continue;
    // Refuse handlers also referenced from script or uncertain dynamic source.
    if (new RegExp('\\bthis\\.' + name + '\\b').test(script.slice(parent.start, parent.end))) continue;
    const restored = sourceHandler({name, params: [m[2]], body_full: src.script.slice(original.body.start, original.body.end)}, parent, names);
    if (!restored) continue;
    const body = current.body.body, replacement = parser.parseExpression(`({${restored}})`).properties[0];
    if (same(current, replacement)) {
      if (input.repair) {
        const attr = selected[0].attr;
        const start = outer.index + outer[0].indexOf('>') + 1;
        edit(start + attr.loc.start.offset, start + attr.loc.end.offset, `on-${source.event}="${source.expression}"`);
        changes.push('restored_source_loop_argument_binding');
      }
      continue;
    }
    if (body.length !== replacement.body.body.length + 2) continue;
    const declaration = s => s?.type === 'VariableDeclaration' && s.kind === 'const' && s.declarations.length === 1
      && s.declarations[0].id.type === 'Identifier' && s.declarations[0];
    const array = declaration(body[0]), item = declaration(body[1]);
    if (!array || !item || !array.init || !same(array.init,
        parser.parseExpression(`this.data.get('${source.loop.collection}')`))) continue;
    const lookup = item.init;
    if (item.id.name !== m[2] || lookup?.type !== 'MemberExpression' || !lookup.computed
        || lookup.object.name !== array.id.name || lookup.property.type !== 'MemberExpression'
        || lookup.property.computed || lookup.property.object.name !== current.params[0].name
        || lookup.property.property.name !== 'index') continue;
    if (!body.slice(2).every((s, i) => same(s, replacement.body.body[i]))) continue;
    if (!input.repair) continue;
    const attr = selected[0].attr;
    const start = outer.index + outer[0].indexOf('>') + 1;
    edit(start + attr.loc.start.offset, start + attr.loc.end.offset, `on-${source.event}="${source.expression}"`);
    edit(offset + current.start, offset + current.end, restored);
    changes.push('restored_source_loop_payload_handler');
  }
}

function repairMounted(ctx, src, sourceMethods, names) {
  const {input, parent, script, offset, edit, changes, findings} = ctx;
  const mounted = one(src.object, 'mounted'), inited = one(parent, 'inited'), attached = one(parent, 'attached');
  if (!method(mounted) || mounted.params.length || !method(inited) || inited.params.length
      || !method(attached) || attached.params.length
      || ['created', 'beforeCreate', 'beforeMount'].some(n => one(src.object, n))
      || one(parent, 'compiled')) return;
  const methodNames = new Set(parent.properties.filter(method).map(key));
  const init = one(sourceMethods, 'initData');
  const expanded = [];
  for (const stmt of mounted.body.body) {
    if (callName(stmt) === 'initData') {
      if (stmt.expression.arguments.length || !method(init) || init.params.length
          || !init.body.body.length || !init.body.body.every(s => simpleCall(s, parent))) return;
      expanded.push(...init.body.body);
    } else expanded.push(stmt);
  }
  // Only no-result existing method calls, or one conditional wrapping such calls.
  const valid = s => {
    const n = callName(s);
    if (n) return methodNames.has(n) && s.expression.arguments.every(a =>
      ['StringLiteral', 'NumericLiteral', 'BooleanLiteral', 'NullLiteral'].includes(a.type));
    return s.type === 'IfStatement' && !s.alternate && s.consequent.type === 'BlockStatement'
      && s.consequent.body.every(x => callName(x) && simpleCall(x, parent))
      && s.test.type === 'MemberExpression' && !s.test.computed && thisMember(s.test.object)
      && names.has(s.test.object.property.name);
  };
  if (!expanded.length || !expanded.every(valid)) return;
  let expected;
  try { expected = expanded.map(s => translated(s, names, methodNames)); } catch (_) { return; }
  const early = inited.body.body, late = attached.body.body;
  // A source watcher may already be registered in attached. A pure mounted
  // call misplaced in inited must run AFTER these exact registrations, not
  // disappear from the phase proof because late.length includes a watcher.
  const sourceWatch = one(src.object, 'watch')?.value;
  const exactWatcher = stmt => {
    if(callName(stmt)!=='watch'||stmt.expression.arguments.length!==2)return false;
    const [field,callback]=stmt.expression.arguments;
    if(field.type!=='StringLiteral'||!names.has(field.value)||!['ArrowFunctionExpression','FunctionExpression'].includes(callback.type)
      ||callback.async||callback.generator||callback.params.length||callback.body.type!=='BlockStatement')return false;
    const option=one(sourceWatch,field.value);
    if(option?.value?.type==='ObjectExpression'&&option.value.properties.some(p=>
      !['handler','deep','immediate'].includes(key(p))||(key(p)==='deep'&&p.value?.type!=='BooleanLiteral')
      ||(key(p)==='immediate'&&!(p.value?.type==='BooleanLiteral'&&p.value.value===false))))return false;
    const handler=method(option)?option:one(option?.value,'handler');
    if(!method(handler)||handler.params.length||!handler.body.body.length
      ||!handler.body.body.every(s=>simpleCall(s,parent)&&simpleCall(s,sourceMethods)))return false;
    return same(callback.body,handler.body);
  };
  if(early.length===expected.length&&early.every((s,i)=>same(s,expected[i])&&simpleCall(s,parent))
    &&late.length&&late.every(exactWatcher)
    &&new Set(late.map(s=>s.expression.arguments[0].value)).size===late.length){
    findings.push({code:'source_mounted_order_not_landed',location:'script.attached',
      message:'Source mounted calls must run in attached after the proven source watcher registrations.'});
    if(input.repair){
      edit(offset+early[0].start,offset+early.at(-1).end,'');
      edit(offset+attached.body.end-1,offset+attached.body.end-1,
        ';\n'+early.map(s=>script.slice(s.start,s.end)).join(';\n')+';\n');
      changes.push('restored_source_mounted_after_proven_watchers');
    }
    return;
  }
  const movedCount = expected.length - late.length;
  if (movedCount < 0 || movedCount > early.length) return;
  const prefixLength = early.length - movedCount;
  const prefix = early.slice(0, prefixLength), moved = early.slice(prefixLength);
  // Keep only source-named watcher registrations in inited. No unknown startup
  // effects may be moved across, or silently discarded from, either hook.
  if (!prefix.every(s => callName(s) === 'watch' && s.expression.arguments.length === 2
      && s.expression.arguments[0].type === 'StringLiteral'
      && one(sourceWatch, s.expression.arguments[0].value)
      && ['ArrowFunctionExpression', 'FunctionExpression'].includes(s.expression.arguments[1].type))) return;
  const observed = [...moved, ...late];
  const sameBag = JSON.stringify(observed.map(canonical).sort()) === JSON.stringify(expected.map(canonical).sort());
  const ordered = observed.every((s, i) => same(s, expected[i]));
  if (sameBag && (moved.length || !ordered)) findings.push({code: 'source_mounted_order_not_landed',
    location: 'script.attached', message: 'Source mounted actions must run once in attached in source order, not in inited or reordered.'});
  if (!moved.length || !ordered || !moved.every(s => simpleCall(s, parent))) return;
  if (!input.repair) return;
  // Remove only the proven suffix; preserve watcher text verbatim.
  edit(offset + moved[0].start, offset + moved[moved.length - 1].end, '');
  edit(offset + attached.body.start + 1, offset + attached.body.start + 1,
    '\n' + moved.map(s => script.slice(s.start, s.end)).join('\n') + '\n');
  changes.push('restored_source_mounted_phase_order');
}

function repairWatchPersistence(ctx, src, names) {
  watchPersistence(ctx, src, names, {one, key, method, same, callName, translated});
}

function repairSourceWatcherOption(ctx, src, names) {
  const {parent,input,script,offset,edit,changes,findings}=ctx;
  const option=one(parent,'watcher'),sourceWatch=one(src.object,'watch')?.value,sourceMethods=one(src.object,'methods')?.value;
  if(option?.type!=='ObjectProperty'||option.value.type!=='ObjectExpression'||sourceWatch?.type!=='ObjectExpression'
    ||!sourceMethods||one(src.object,'watcher')||one(parent,'watch')||one(sourceMethods,'watch')
    ||['beforeCreate','created','beforeMount'].some(n=>one(src.object,n)))return false;
  const entries=sourceWatch.properties,actual=option.value.properties;
  if(!entries.length||actual.length!==entries.length||new Set(entries.map(key)).size!==entries.length)return false;
  const callbacks=[];
  for(const entry of entries){
    const field=key(entry),descriptor=entry.value;
    if(!field||!names.has(field)||!/^[$A-Z_a-z][$\w]*$/.test(field))return false;
    // San root watches observe nested changes. Do not use this conversion for
    // shallow/default Vue watchers, whose observation contract differs.
    if(descriptor?.type!=='ObjectExpression'||descriptor.properties.length!==2
      ||descriptor.properties.some(p=>!['handler','deep'].includes(key(p)))
      ||one(descriptor,'deep')?.value?.type!=='BooleanLiteral'||one(descriptor,'deep').value.value!==true)return false;
    const handler=one(descriptor,'handler'),target=one(option.value,field);
    if(!method(handler)||handler.params.length||!handler.body.body.length||!method(target)||target.params.length
      ||!handler.body.body.every(s=>simpleCall(s,sourceMethods)&&simpleCall(s,parent))||!same(handler.body,target.body))return false;
    callbacks.push(`this.watch(${JSON.stringify(field)},()=>${canonical(target.body)});`);
  }
  let existing=false,reflection=false;
  traverse(ctx.ast,{CallExpression(p){if(thisMember(p.node.callee,'watch'))existing=true;},MemberExpression(p){
    if((!p.node.computed&&p.node.property.name==='watcher')||(p.node.computed&&p.node.property.value==='watcher'))reflection=true;
  }});
  if(existing||reflection)return false;
  const early=one(parent,'inited'),late=one(parent,'attached'),mounted=one(src.object,'mounted');
  if((early&&!method(early))||(late&&!method(late))||(mounted&&!method(mounted))
    ||early?.params.length||late?.params.length||mounted?.params.length)return false;
  const expected=mounted?.body.body||[],observed=[...(early?.body.body||[]),...(late?.body.body||[])];
  if(!expected.every(s=>simpleCall(s,sourceMethods)&&simpleCall(s,parent))||expected.length!==observed.length
    ||!observed.every((s,i)=>same(s,expected[i])))return false;
  const index=parent.properties.indexOf(option),next=parent.properties[index+1],previous=parent.properties[index-1];
  let removeStart=option.start,removeEnd=option.end;
  if(next){if(!/^\s*,\s*$/.test(script.slice(option.end,next.start)))return false;removeEnd=next.start;}
  else if(previous){if(!/^\s*,\s*$/.test(script.slice(previous.end,option.start)))return false;removeStart=previous.end;}
  else return false;
  findings.push({code:'source_watcher_option_not_landed',location:'script.watcher',
    message:'Source-proven watcher callbacks must be registered in inited before mounted actions, not left in a non-San watcher option.'});
  if(!input.repair)return false;
  // This transaction owns both hooks, so the other phase mover must not edit
  // the same statements during this invocation.
  const additions=[];
  if(early)edit(offset+early.start,offset+early.end,`inited(){${callbacks.join('')}}`);
  else additions.push(`inited(){${callbacks.join('')}}`);
  const body=expected.map(canonical).join(';');
  if(late)edit(offset+late.start,offset+late.end,`attached(){${body}}`);
  else if(body)additions.push(`attached(){${body}}`);
  edit(offset+removeStart,offset+removeEnd,'');
  if(additions.length)edit(offset+parent.start+1,offset+parent.start+1,additions.join(',')+',');
  changes.push('registered_source_proven_watcher_option_before_mounted');
  return true;
}

function repairBooleanBindings(ctx, src, names) {
  const {input, parent, script, offset, edit, changes} = ctx;
  if (!input.repair) return;
  const sourceData = one(src.object, 'data'), targetData = one(parent, 'initData');
  const returned = m => method(m) && !m.params.length && m.body.body.length === 1
    && m.body.body[0].type === 'ReturnStatement' && m.body.body[0].argument?.type === 'ObjectExpression'
    ? m.body.body[0].argument : null;
  const a = returned(sourceData), b = returned(targetData);
  if (!a || !b) return;
  const outer = /<template\b[^>]*>([\s\S]*?)<\/template\s*>/i.exec(input.code);
  if (!outer) return;
  const sources = loopNodes(src.template, true), targets = loopNodes(outer[1], false), additions = new Map();
  for (const source of sources) {
    let expr;
    try {expr = parser.parseExpression(source.expression || '');} catch (_) {continue;}
    if (expr.type !== 'AssignmentExpression' || expr.operator !== '=' || expr.left.type !== 'Identifier'
        || expr.right.type !== 'BooleanLiteral' || !names.has(expr.left.name)) continue;
    const field = expr.left.name, literal = expr.right.value;
    if (one(a, field)?.value?.type !== 'BooleanLiteral' || one(b, field)?.value?.type !== 'BooleanLiteral') continue;
    const equivalent = x => {
      try {return x.tag === source.tag && x.event === source.event && same(parser.parseExpression(x.expression), expr);}
      catch (_) {return false;}
    };
    // Source .self events are deliberately absent from loopNodes: do not turn a
    // backdrop-only setter into an unconditional setter or count it as missing.
    if (sources.filter(equivalent).length !== 1) continue;
    const matches = targets.filter(equivalent);
    if (matches.length !== 1) continue;
    const contract = `${field}:${literal}`;
    let name = additions.get(contract)?.name;
    if (!name) {
      name = `__sourceSet_${field}_${literal}`;
      while (parent.properties.some(p=>key(p)===name)) name += '_';
      additions.set(contract, {name, text:`${name}() { this.data.set(${JSON.stringify(field)}, ${literal}); }`});
    }
    const attr = matches[0].attr, start = outer.index + outer[0].indexOf('>') + 1;
    edit(start + attr.loc.start.offset, start + attr.loc.end.offset, `on-${source.event}="${name}"`);
  }
  if (additions.size) {
    edit(offset + parent.start + 1, offset + parent.start + 1,
      '\n' + [...additions.values()].map(x=>x.text).join(',\n') + ',\n');
    changes.push('restored_unique_source_boolean_event_bindings');
  }
}

// Compose existing literal-root contracts with an exact, source-owned setter
// helper. This is a statement-only normalization, not arbitrary-key migration:
// the entire source caller (reads, guards, values, notifications and ordering)
// must equal the target caller after this one proven indirection is removed.
function repairCompleteInternalCallers(ctx,src,methods){
  if(!ctx.input.repair)return false;
  const forbidden=new Set(['__proto__','prototype','constructor','data','fire','watch','initData','inited','attached','disposed']);
  const ordinary=name=>typeof name==='string'&&/^[A-Za-z][\w$]*$/.test(name)&&!forbidden.has(name);
  const plain=o=>t.isObjectExpression(o)&&o.properties.every(p=>key(p))
    &&new Set(o.properties.map(key)).size===o.properties.length;
  const factory=one(src.object,'data'),targetFactory=one(ctx.parent,'initData');
  if(!plain(methods)||!plain(ctx.parent)||one(ctx.parent,'methods')||one(ctx.parent,'mixins')||one(ctx.parent,'extends')
      ||one(ctx.parent,'data')||one(ctx.parent,'fire')||!method(factory)||factory.params.length
      ||factory.body.body.length!==1||!t.isReturnStatement(factory.body.body[0])
      ||!plain(factory.body.body[0].argument)||factory.body.body[0].argument.properties.some(p=>!t.isObjectProperty(p)||p.computed)
      ||!method(targetFactory))return false;
  const state=factory.body.body[0].argument,fields=new Set(state.properties.map(key));
  const allFields=new Set([...fields,...(one(src.object,'props')?.value?.properties??[]).map(key),
    ...(one(src.object,'computed')?.value?.properties??[]).map(key)]);
  const helpers=new Map(),parse=s=>parser.parseExpression('({'+s+'})').properties[0];
  for(const source of methods.properties){
    const name=key(source),target=one(ctx.parent,name);
    if(!ordinary(name)||!method(source)||source.params.length!==2||source.params.some(p=>!t.isIdentifier(p))
        ||!method(target)||source.params[0].name===source.params[1].name||source.body.directives?.length)continue;
    const [a,b]=source.params.map(p=>p.name);
    if(same(source,parse(`${name}(${a},${b}){this[${a}]=${b};}`))
        &&same(target,parse(`${name}(${a},${b}){this.data.set(${a},${b});}`)))helpers.set(name,'set');
    if(!one(methods,'$emit')&&!one(src.object,'$emit')&&!allFields.has('$emit')
        &&same(source,parse(`${name}(${a},${b}){this.$emit(${a},${b});}`))
        &&same(target,parse(`${name}(${a},${b}){this.fire(${a},${b});}`)))helpers.set(name,'emit');
  }
  if(!helpers.size)return false;
  // An internally replaced/escaped helper is not a stable indirection proof.
  for(const object of [methods,ctx.parent])for(const property of object.properties){
    if(helpers.has(key(property)))continue;
    const inspect=(n,parent=null)=>{if(!n||typeof n!=='object')return;
      if(t.isAssignmentExpression(n)||t.isUpdateExpression(n)){
        const lhs=t.isAssignmentExpression(n)?n.left:n.argument;
        if(thisMember(lhs)&&helpers.has(lhs.property.name))helpers.delete(lhs.property.name);
        if(t.isMemberExpression(lhs)&&t.isThisExpression(lhs.object)&&lhs.computed){
          if(t.isStringLiteral(lhs.property))helpers.delete(lhs.property.value);else helpers.clear();
        }
      }
      if(t.isMemberExpression(n)&&t.isThisExpression(n.object)){
        const name=n.computed&&t.isStringLiteral(n.property)?n.property.value:!n.computed&&n.property.name;
        if(helpers.has(name)&&!(t.isCallExpression(parent)&&parent.callee===n&&!n.computed))helpers.delete(name);
      }
      for(const [k,v] of Object.entries(n))if(!['loc','extra','comments'].includes(k)){
        if(Array.isArray(v))v.forEach(child=>inspect(child,n));else if(v&&typeof v==='object')inspect(v,n);
      }
    };inspect(property);
  }
  const methodsNamed=new Set(methods.properties.map(key));
  function normalize(fn,source){
    const copy=t.cloneNode(fn,true),tree=t.file(t.program([t.expressionStatement(t.objectExpression([copy]))]));
    let root,bad=false,lowered=0;
    traverse(tree,{ObjectMethod(p){root=p;p.stop();}});
    root.traverse({
      Function(p){if(!p.isArrowFunctionExpression())bad=true;},
      IfStatement:{exit(p){
        // Braces around a single expression do not introduce declarations or
        // change dangling-else ownership. Compare this harmless spelling only;
        // never flatten lexical declarations, directives or nested if nodes.
        for(const field of ['consequent','alternate']){
          const body=p.node[field];
          if(t.isBlockStatement(body)&&!body.directives?.length&&body.body.length===1
              &&t.isExpressionStatement(body.body[0]))p.node[field]=body.body[0];
        }
      }},
      MemberExpression(p){if(!source||!t.isThisExpression(p.node.object))return;
        if(p.node.computed){bad=true;return;}
        const name=p.node.property.name;
        if(p.parentPath.isCallExpression()&&p.parentPath.node.callee===p.node&&methodsNamed.has(name))return;
        if(!allFields.has(name)||p.parentPath.isAssignmentExpression()&&p.parentPath.node.left===p.node
            ||p.parentPath.isUpdateExpression()){bad=true;return;}
        p.replaceWith(parser.parseExpression('this.data.get('+JSON.stringify(name)+')'));p.skip();
      },
      CallExpression:{exit(p){
        const n=p.node;if(!thisMember(n.callee)||!helpers.has(n.callee.property.name))return;
        if(n.optional||n.arguments.length!==2||!p.parentPath.isExpressionStatement()
            ||n.arguments.some(a=>t.isSpreadElement(a))){bad=true;return;}
        const kind=helpers.get(n.callee.property.name);
        if(kind==='set'){
          const field=t.isStringLiteral(n.arguments[0])&&n.arguments[0].value;
          if(!ordinary(field)||!fields.has(field)||one(methods,field)||one(ctx.parent,field)
              ||one(one(src.object,'props')?.value,field)||one(one(src.object,'computed')?.value,field)
              ||one(one(ctx.parent,'computed')?.value,field)){bad=true;return;}
          n.callee=parser.parseExpression('this.data.set');
        }else n.callee=parser.parseExpression('this.fire');
        lowered++;
      }}
    });
    return {node:copy,bad,lowered};
  }
  const plans=[];
  for(const source of methods.properties){
    const name=key(source),target=one(ctx.parent,name);
    if(helpers.has(name)||!ordinary(name)||!method(source)||!method(target)
        ||source.params.some(p=>!t.isIdentifier(p))||source.body.directives?.length||target.body.directives?.length)continue;
    const a=normalize(source,true),b=normalize(target,false);
    if(!a.bad&&!b.bad&&b.lowered&&same(a.node,b.node))plans.push({target,node:b.node});
  }
  for(const plan of plans)ctx.edit(ctx.offset+plan.target.start,ctx.offset+plan.target.end,canonical(plan.node));
  if(plans.length)ctx.changes.push('normalized_complete_source_internal_callers_v7');
  for(const plan of plans)ctx.changes.push('normalized_complete_source_internal_caller_v7:'+key(plan.target));
  return plans.length>0;
}

module.exports = function sourcePhaseRepairs(ctx) {
  if (!ctx.input.vue) return;
  const src = sourceInfo(ctx.input.vue);
  if (!src) return;
  const methods = one(src.object, 'methods')?.value;
  const names = new Set((ctx.input.ssm?.script?.options?.data || []).map(x => x.name));
  const aggregates=asyncAggregates.analyze(ctx.input);
  ctx.findings.push(...aggregates.findings);
  if(ctx.input.repair&&aggregates.edits.length){
    for(const e of aggregates.edits)ctx.edit(e.start,e.end,e.replacement);
    ctx.changes.push(...aggregates.changes);
    // Reparse before any other method/body edits; no stale offset overlap.
    return;
  }
  if(repairCompleteInternalCallers(ctx,src,methods))return;
  if(repairSourceWatcherOption(ctx,src,names))return;
  // Invalid/ambiguous template syntax must not hide independently provable
  // script lifecycle/watch findings. Template edits commit atomically only.
  const templateTransaction = fn => {
    const pending = [], changes = [], findings = [];
    const local = {...ctx, edit:(...args)=>pending.push(args), changes, findings};
    try {fn(local);} catch (_) {return;}
    pending.forEach(args=>ctx.edit(...args));
    ctx.changes.push(...changes);
    ctx.findings.push(...findings);
  };
  templateTransaction(local=>repairPayload(local, src, methods, names));
  // Avoid applying the expanded-sequence mover to a wrapper already assessed
  // here; both must not edit the same hook suffix in one transaction.
  startupPhase(ctx, src, methods, {one, method, same, callName});
  if (!ctx.changes.some(n => ['removed_source_proven_duplicate_startup',
      'relocated_source_proven_startup_wrapper'].includes(n))) repairMounted(ctx, src, methods, names);
  repairWatchPersistence(ctx, src, names);
  templateTransaction(local=>repairBooleanBindings(local, src, names));
  preserveMethods(ctx.methodContext||ctx, src, methods);
  sourceRecordUpdates(ctx, src, methods);
  sourceComputedCollections(ctx, src);
  sourceSharedSwaps(ctx, src, methods);
  sourceParentInitialization(ctx, src, methods);
  sourceFilterMethods(ctx, src, methods);
};
