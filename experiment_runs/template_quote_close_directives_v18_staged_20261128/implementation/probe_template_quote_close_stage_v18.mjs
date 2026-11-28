import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs'
import {interpolationQuoteEdits} from './staging_v18_template_quotes.mjs'
import {rootClassCloseEdits} from './staging_v18_root_class_close.mjs'

const input=JSON.parse(fs.readFileSync(0,'utf8'))
const require=createRequire(pathToFileURL(input.repository+'/package.json'))
const {templateRegions}=await import(pathToFileURL(input.browser+'/attribute-syntax.mjs'))
const apply=(code,plans)=>{for(const e of [...plans].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end);return code}
const closes=rootClassCloseEdits(input.code,templateRegions(input.source,require,true),templateRegions(input.code,require),require)
let code=apply(input.code,closes)
const quotes=interpolationQuoteEdits(code,templateRegions(code,require),require)
code=apply(code,quotes)
const san=require('san'),results=[]
for(const region of templateRegions(code,require)){
  try{san.parseTemplate(region.text);require('@vue/compiler-dom').parse(region.text);results.push({scope:region.scope,status:'pass'})}
  catch(error){results.push({scope:region.scope,status:'fail',error:String(error.message)})}
}
process.stdout.write(JSON.stringify({code,closes,quotes,regions:results}))
