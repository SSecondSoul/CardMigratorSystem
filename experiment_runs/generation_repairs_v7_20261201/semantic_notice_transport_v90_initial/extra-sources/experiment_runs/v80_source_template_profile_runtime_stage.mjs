// Capability evaluator for a Source read-plan. No Vue runtime, Source component
// execution, instance proxy, method invocation, DOM generation or target rewrite.
export function evaluateSourceProfile(component,plan){
  const tokens=[],plain=value=>value!==null&&typeof value==='object'
    &&(Array.isArray(value)?Object.getPrototypeOf(value)===Array.prototype:Object.getPrototypeOf(value)===Object.prototype||Object.getPrototypeOf(value)===null)
  const box=(value,path=null)=>({value,path}),record=(path,kind='value')=>{if(path)tokens.push({path:[...path],kind})}
  const primitive=value=>value===null||!['object','function','symbol'].includes(typeof value)
  const queries=new Set(['includes','indexOf','join','toLowerCase','toUpperCase','trim','toString','toFixed','replace','split','padStart'])
  function get(base,key){
    if(!primitive(key)||['__proto__','prototype','constructor'].includes(String(key)))throw Error('profile_member_key_scope_unproven')
    const value=base.value
    if(plain(value)){
      key=Array.isArray(value)&&/^(?:0|[1-9]\d*)$/.test(String(key))&&Number(key)<4294967295?Number(key):String(key)
      const path=base.path&&base.path.concat(key)
      const descriptor=Object.getOwnPropertyDescriptor(value,key)
      if(descriptor&&!('value' in descriptor))throw Error('profile_accessor_scope_unproven')
      if(!descriptor&&key in (Array.isArray(value)?Array.prototype:Object.prototype))throw Error('profile_inherited_member_scope_unproven')
      if(Array.isArray(value)&&key==='length')record(base.path,'length');else record(path)
      return box(descriptor?.value,path)
    }
    if(!primitive(value)||value===null||value===undefined)throw Error('profile_receiver_scope_unproven')
    return box(value[key])
  }
  function expression(ir,locals){
    const [op,...args]=ir
    if(op==='literal')return box(args[0])
    if(op==='undefined')return box(undefined)
    if(op==='number')return box(args[0]==='NaN'?NaN:Infinity)
    if(op==='local'){if(!locals.has(args[0]))throw Error('profile_local_scope_unproven');return locals.get(args[0])}
    if(op==='root'){record([args[0]]);return box(component.data.get(args[0]),[args[0]])}
    if(op==='get')return get(expression(args[0],locals),expression(args[1],locals).value)
    if(op==='args'){
      for(const arg of args[0])if(!primitive(expression(arg,locals).value))throw Error('profile_formatter_scalar_arguments_required')
      return box(undefined)
    }
    if(op==='logical'){
      const left=expression(args[1],locals),v=left.value
      return args[0]==='&&'?v?expression(args[2],locals):left:args[0]==='||'?v?left:expression(args[2],locals):v==null?expression(args[2],locals):left
    }
    if(op==='conditional')return expression(expression(args[0],locals).value?args[1]:args[2],locals)
    if(op==='array')return box(args[0].map(v=>expression(v,locals).value))
    if(op==='object')return box(Object.fromEntries(args[0].map(([k,v])=>[k,expression(v,locals).value])))
    if(op==='unary'){
      const value=expression(args[1],locals).value
      if(args[0]==='!')return box(!value)
      if(!primitive(value))throw Error('profile_coercion_scope_unproven')
      return box(args[0]==='+'?+value:args[0]==='-'?-value:args[0]==='typeof'?typeof value:undefined)
    }
    if(op==='binary'){
      const a=expression(args[1],locals).value,b=expression(args[2],locals).value
      if(['===','!=='].includes(args[0]))return box(args[0]==='==='?a===b:a!==b)
      if(!primitive(a)||!primitive(b))throw Error('profile_coercion_scope_unproven')
      const f={'+':()=>a+b,'-':()=>a-b,'*':()=>a*b,'/':()=>a/b,'%':()=>a%b,'**':()=>a**b,
        '==':()=>a==b,'!=':()=>a!=b,'<':()=>a<b,'<=':()=>a<=b,'>':()=>a>b,'>=':()=>a>=b}[args[0]]
      if(!f)throw Error('profile_operator_scope_unproven');return box(f())
    }
    if(op==='template'){
      const values=args[1].map(v=>expression(v,locals).value)
      if(values.some(v=>!primitive(v)))throw Error('profile_coercion_scope_unproven')
      return box(args[0].map((s,i)=>s+(i<values.length?String(values[i]):'')).join(''))
    }
    if(op==='native'||op==='math'){
      const values=args[1].map(v=>expression(v,locals).value)
      if(values.some(v=>!primitive(v)))throw Error('profile_native_argument_scope_unproven')
      return box(op==='native'?({Number,String,Boolean}[args[0]])(...values):Math[args[0]](...values))
    }
    if(op==='query'){
      const base=expression(args[0],locals),method=args[1],values=args[2].map(v=>expression(v,locals).value)
      if(!queries.has(method))throw Error('profile_query_scope_unproven')
      if(Array.isArray(base.value)&&plain(base.value)&&['includes','indexOf','join'].includes(method)){
        if(method==='join'&&base.value.some(value=>!primitive(value)))throw Error('profile_query_element_scope_unproven')
        record(base.path,'iterate');return box(Reflect.apply(Array.prototype[method],base.value,values))
      }
      if(!primitive(base.value)||base.value==null||values.some(v=>!primitive(v)))throw Error('profile_query_receiver_scope_unproven')
      const proto=typeof base.value==='string'?String.prototype:typeof base.value==='number'?Number.prototype:Boolean.prototype
      if(typeof proto[method]!=='function')throw Error('profile_query_receiver_scope_unproven')
      return box(Reflect.apply(proto[method],base.value,values))
    }
    throw Error('profile_ir_scope_unproven')
  }
  function run(rows,locals){
    for(const row of rows){
      if(row[0]==='read'||row[0]==='display'){
        const value=expression(row[1],locals).value
        if(row[0]==='display'&&value!==null&&typeof value==='object')throw Error('profile_object_display_contract_required')
      }else if(row[0]==='branches'){
        for(const [test,body]of row[1])if(test===null||expression(test,locals).value){run(body,locals);break}
      }else if(row[0]==='for'){
        const input=expression(row[1],locals),value=input.value
        if(value===null||value===undefined)continue
        if(Array.isArray(value)&&plain(value)){
          record(input.path,'iterate')
          for(let index=0;index<value.length;index++){
            const descriptor=Object.getOwnPropertyDescriptor(value,index)
            if(descriptor&&!('value' in descriptor))throw Error('profile_array_accessor_scope_unproven')
            const inner=new Map(locals);inner.set(row[2],box(descriptor?.value,input.path&&input.path.concat(index)))
            if(row[3])inner.set(row[3],box(index));run(row[4],inner)
          }
        }else if(Number.isInteger(value)&&value>=0&&value<=10000){
          for(let index=0;index<value;index++){const inner=new Map(locals);inner.set(row[2],box(index+1));if(row[3])inner.set(row[3],box(index));run(row[4],inner)}
        }else throw Error('profile_loop_input_contract_required')
      }else throw Error('profile_statement_scope_unproven')
    }
  }
  run(plan,new Map())
  return [...new Map(tokens.map(token=>[JSON.stringify([token.kind,token.path]),token])).values()]
}
export const scope={production_admission:false,computed_invalidation_contract_proven:false,source_target_template_match_proven:false}
