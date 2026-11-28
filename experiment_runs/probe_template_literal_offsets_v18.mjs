import fs from 'node:fs'
import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {decodeStaticTemplate,mapTemplateEdit,encodeTemplateFragment} from './staging_v18_template_literal_offsets.mjs'
import {interpolationQuoteEdits} from './staging_v18_template_quotes.mjs'

const input=JSON.parse(fs.readFileSync(0,'utf8')),require=createRequire(pathToFileURL(input.repository+'/package.json')),
  parser=require('@babel/parser'),san=require('san')
const cook=token=>{const n=parser.parseExpression(token);return n.type==='StringLiteral'?n.value:n.quasis[0].value.cooked}
const cases=[
  ['plain_backtick','`hello`'],
  ['escaped_newline',"'a\\nb'"],
  ['escaped_quote',"'a\\'b'"],
  ['hex','`a\\x22b`'],
  ['unicode','`a\\u0022b`'],
  ['unicode_codepoint','`a\\u{1f600}b`'],
  ['crlf','`a\r\nb`'],
  ['escaped_crlf','`a\\\r\nb`'],
  ['escaped_lf','`a\\\nb`'],
  ['null','`a\\0b`'],
  ['backslash','`a\\\\b`'],
  ['escaped_interpolation','`\\${value}`'],
]
const decoded=cases.map(([name,token])=>{
  const raw=token.slice(1,-1),cooked=cook(token),result=decodeStaticTemplate(raw,cooked,token[0])
  const round=token[0]+encodeTemplateFragment(cooked,token[0])+token[0]
  return {name,passed:!!result&&cook(round)===cooked&&result.map[0]===0&&result.map.at(-1)===raw.length,
    token,cooked,map:result?.map,round}
})
// These are whole JS tokens, not HTML strings: replacement must survive cooking.
const tokens=[
  ['backtick_embedded_quote','`<div title="{{\'a"b\'}}"></div>`','a"b'],
  ['single_js_literal',"'<div title=\"{{\"yes\"}}\"></div>'",'yes'],
  ['double_js_literal','"<div title=\'{{\'yes\'}}\'></div>"','yes'],
  ['backtick_interpolation_text','`<div title="{{caption === "on" ? \'\\${value}\' : "no"}}"></div>`',null],
  ['backtick_literal_tick','`<div title="{{caption === "on" ? \'\\`\' : "no"}}"></div>`',null],
]
const edits=tokens.map(([name,token,expected])=>{
  const cooked=cook(token),raw=token.slice(1,-1),mapping=decodeStaticTemplate(raw,cooked,token[0]),offset=100
  if(!mapping)return {name,passed:false,reason:'could_not_map_input'}
  const region={text:cooked,offset,literalMap:mapping.map,literalQuote:token[0]},
    proposed=interpolationQuoteEdits('',[region],require),mapped=proposed.map(e=>mapTemplateEdit(e,region))
  if(mapped.some(e=>!e))return {name,passed:false,reason:'unmapped_edit_boundary'}
  let after=raw
  for(const e of [...mapped].sort((a,b)=>b.start-a.start))after=after.slice(0,e.start-offset)+e.replacement+after.slice(e.end-offset)
  const next=token[0]+after+token[0],value=cook(next),tree=san.parseTemplate(value),expr=tree.children[0].props[0].expr
  const passed=proposed.length>0&&(expected===null||expr.value===expected)
  return {name,passed,before:token,after:next,cooked:value,expr,mapped}
})
const astral=decodeStaticTemplate('\\u{1f600}',String.fromCodePoint(0x1f600),'`')
const boundaryTest=mapTemplateEdit({start:1,end:1,replacement:'x'},
  {text:astral.text,offset:0,literalMap:astral.map,literalQuote:'`'})===null
process.stdout.write(JSON.stringify({decoded,edits,reject_mid_surrogate_escape_boundary:boundaryTest,
  successful:decoded.every(r=>r.passed)&&edits.every(r=>r.passed)&&boundaryTest}))
