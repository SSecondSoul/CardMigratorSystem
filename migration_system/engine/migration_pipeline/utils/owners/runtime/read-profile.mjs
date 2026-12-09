// Interpret an automatically Source-derived read plan. No DOM generation or
// component execution. Deferred helper reads join the frame at native rendering.
export function evaluateIdentityProfile(context,plan,methods={},options={}){
  const primitive=value=>value===null||!['object','function','symbol'].includes(typeof value)
  const values=(args,locals)=>args.map(arg=>expression(arg,locals))
  function expression(ir,locals){
    const [op,...args]=ir
    if(op==='literal')return args[0]
    if(op==='undefined')return undefined
    if(op==='number')return args[0]==='NaN'?NaN:Infinity
    if(op==='root')return context.root(args[0])
    if(op==='local'){if(!locals.has(args[0]))throw Error('identity_profile_local_required');return locals.get(args[0])}
    if(op==='get')return context.get(expression(args[0],locals),expression(args[1],locals))
    if(op==='args'){
      if(values(args[0],locals).some(value=>!primitive(value)))throw Error('identity_profile_scalar_input_formatter_required')
      return undefined
    }
    if(op==='deferred'){
      const parameters=values(args[1],locals)
      if(!methods[args[0]])throw Error('identity_profile_closed_method_required')
      return options.defer_methods?undefined:methods[args[0]](context,...parameters)
    }
    if(op==='logical'){
      const value=expression(args[1],locals)
      return args[0]==='&&'?value?expression(args[2],locals):value:args[0]==='||'?value?value:expression(args[2],locals):value==null?expression(args[2],locals):value
    }
    if(op==='conditional')return expression(expression(args[0],locals)?args[1]:args[2],locals)
    if(op==='array')return values(args[0],locals)
    if(op==='object')return Object.fromEntries(args[0].map(([key,ir])=>[key,expression(ir,locals)]))
    if(op==='unary'){
      const value=expression(args[1],locals)
      if(args[0]==='!')return !value
      if(!primitive(value))throw Error('identity_profile_coercion_unproven')
      return args[0]==='+'?+value:args[0]==='-'?-value:args[0]==='typeof'?typeof value:undefined
    }
    if(op==='binary'){
      const a=expression(args[1],locals),b=expression(args[2],locals)
      if(args[0]==='===')return a===b
      if(args[0]==='!==')return a!==b
      if(!primitive(a)||!primitive(b))throw Error('identity_profile_coercion_unproven')
      const run={'+':()=>a+b,'-':()=>a-b,'*':()=>a*b,'/':()=>a/b,'%':()=>a%b,'**':()=>a**b,
        '==':()=>a==b,'!=':()=>a!=b,'<':()=>a<b,'<=':()=>a<=b,'>':()=>a>b,'>=':()=>a>=b}[args[0]]
      if(!run)throw Error('identity_profile_binary_unproven');return run()
    }
    if(op==='template'){
      const inputs=values(args[1],locals)
      if(inputs.some(value=>!primitive(value)))throw Error('identity_profile_template_coercion_unproven')
      return args[0].map((text,index)=>text+(index<inputs.length?String(inputs[index]):'')).join('')
    }
    if(op==='native'||op==='math'){
      const inputs=values(args[1],locals)
      if(inputs.some(value=>!primitive(value)))throw Error('identity_profile_native_arguments_unproven')
      return op==='native'?({Number,String,Boolean}[args[0]])(...inputs):context.invoke(Math,args[0],inputs)
    }
    if(op==='query')return context.invoke(expression(args[0],locals),args[1],values(args[2],locals))
    throw Error('identity_profile_expression_unproven')
  }
  function run(rows,locals){
    for(const row of rows){
      if(row[0]==='read'||row[0]==='display'){
        const value=expression(row[1],locals)
        if(row[0]==='display'&&value!==null&&typeof value==='object')throw Error('identity_profile_object_display_unproven')
      }else if(row[0]==='branches'){
        for(const [test,body]of row[1])if(test===null||expression(test,locals)){run(body,locals);break}
      }else if(row[0]==='for'){
        const input=expression(row[1],locals)
        if(input==null)continue
        if(Array.isArray(input)){
          let index=0
          for(const item of context.iterate(input)){
            const inner=new Map(locals);inner.set(row[2],item);if(row[3])inner.set(row[3],index++)
            run(row[4],inner)
          }
        }else if(Number.isInteger(input)&&input>=0&&input<=10000){
          for(let index=0;index<input;index++){const inner=new Map(locals);inner.set(row[2],index+1);if(row[3])inner.set(row[3],index);run(row[4],inner)}
        }else throw Error('identity_profile_loop_input_unproven')
      }else throw Error('identity_profile_statement_unproven')
    }
  }
  run(plan,new Map())
  return {production_admission:false,renderer_callback_composition_proven:false}
}

