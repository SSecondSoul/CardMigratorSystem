// Inspect both the raw JS container and actual cooked template; execute no code.
import fs from 'node:fs'
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {interpolationQuoteEdits} from './staging_v18_template_quotes.mjs'

const input=JSON.parse(fs.readFileSync(0,'utf8')),
  require=createRequire(pathToFileURL(input.repository+'/package.json'))
const {templateRegions}=await import(pathToFileURL(input.browser+'/attribute-syntax.mjs'))
const {inspectTarget}=await import(pathToFileURL(input.browser+'/target-syntax.mjs'))
function actualTemplates(code){
  const sfc=require('@vue/compiler-sfc').parse(code),result=[]
  try{
    const ast=require('@babel/parser').parse(sfc.descriptor.script.content,{sourceType:'unambiguous'})
    function visit(n){
      if(!n||typeof n!=='object')return
      if(n.type==='ObjectProperty'&&!n.computed&&(n.key.name??n.key.value)==='template'){
        const value=n.value.type==='StringLiteral'?n.value.value:
          n.value.type==='TemplateLiteral'&&!n.value.expressions.length?n.value.quasis[0].value.cooked:null
        if(typeof value==='string'){
          try{const parsed=require('san').parseTemplate(value);result.push({cooked:value,status:'pass',parsed})}
          catch(error){result.push({cooked:value,status:'fail',error:String(error.message)})}
        }
      }
      for(const [key,value] of Object.entries(n))if(!['loc','extra','comments'].includes(key)){
        if(Array.isArray(value))value.forEach(visit);else if(value&&typeof value==='object')visit(value)
      }
    }
    visit(ast);return {script:'pass',templates:result}
  }catch(error){return {script:'fail',error:String(error.message),templates:result}}
}
const cases=[
  ['backtick_value_quote', '<template><section/></template><script>const san=require("san");const Child=san.defineComponent({template:`<div title="{{\'a"b\'}}"></div>`});module.exports=san.defineComponent({})</script>'],
  ['single_js_literal', '<template><section/></template><script>const san=require("san");const Child=san.defineComponent({template:\'<div title="{{"yes"}}"></div>\'});module.exports=san.defineComponent({})</script>'],
  ['escaped_invalid_child', '<template><section/></template><script>const san=require("san");const Child=san.defineComponent({template:`<div>\\n<span>broken</div>`});module.exports=san.defineComponent({})</script>'],
]
const observations=[]
for(const [name,code] of cases){
  const plans=interpolationQuoteEdits(code,templateRegions(code,require),require)
  let after=code
  for(const e of [...plans].sort((a,b)=>b.start-a.start))after=after.slice(0,e.start)+e.replacement+after.slice(e.end)
  observations.push({name,before:actualTemplates(code),after:actualTemplates(after),plans,
    current_inspector_before:inspectTarget(code,require),current_inspector_after:inspectTarget(after,require),
    before_code:code,after_code:after})
}
const entityTests=[]
for(const template of ['<div title="{{\'a&quot;b\'}}"></div>', '<div title="{{&#39;a&quot;b&#39;}}"></div>']){
  try{entityTests.push({template,status:'parsed',tree:require('san').parseTemplate(template)})}
  catch(error){entityTests.push({template,status:'fail',error:String(error.message)})}
}
process.stdout.write(JSON.stringify({observations,entityTests}))
