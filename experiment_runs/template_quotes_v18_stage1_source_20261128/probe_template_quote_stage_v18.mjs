import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs'
import {interpolationQuoteEdits} from './staging_v18_template_quotes.mjs'

const input=JSON.parse(fs.readFileSync(0,'utf8'))
const require=createRequire(pathToFileURL(input.repository+'/package.json'))
const {templateRegions}=await import(pathToFileURL(input.browser+'/attribute-syntax.mjs'))
const plans=interpolationQuoteEdits(input.code,templateRegions(input.code,require),require)
let code=input.code
for(const e of [...plans].sort((a,b)=>b.start-a.start))code=code.slice(0,e.start)+e.replacement+code.slice(e.end)
const san=require('san'),results=[]
for(const region of templateRegions(code,require)){
  try{san.parseTemplate(region.text);results.push({scope:region.scope,status:'pass'})}
  catch(error){results.push({scope:region.scope,status:'fail',error:String(error.message)})}
}
process.stdout.write(JSON.stringify({code,plans,regions:results}))
