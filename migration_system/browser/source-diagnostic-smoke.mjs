// Test-only: a built workbench and disposable local Flask database. No model.
import fs from 'node:fs'
import puppeteer from 'puppeteer-core'
const config=JSON.parse(fs.readFileSync(0,'utf8'))
const browser=await puppeteer.launch({executablePath:config.executable,headless:true})
try{
  const page=await browser.newPage(),errors=[],origin=new URL(config.url).origin
  page.on('pageerror',e=>errors.push(e.message))
  await page.setRequestInterception(true)
  page.on('request',request=>new URL(request.url()).origin===origin?request.continue():request.abort())
  await page.goto(config.url,{waitUntil:'networkidle0'})
  await page.waitForSelector('.cm-task-row')
  await page.click('.cm-task-row')
  const panel='.cm-tab-body .cm-alert.danger'
  await page.waitForSelector(panel,{timeout:10000})
  const text=await page.$eval(panel,el=>el.textContent)
  const observations=await page.$$eval(panel+' pre',nodes=>nodes.map(el=>({text:el.textContent,hasSpan:!!el.querySelector('span')})))
  const excerpt=observations.find(row=>row.text.includes('<span>'))
  const locations=observations.flatMap(row=>{try{return [JSON.parse(row.text)]}catch{return []}})
  console.log(JSON.stringify({status:'completed',page_errors:errors,
    code_visible:text.includes(config.error_code),location_visible:locations.some(p=>Number.isInteger(p.line)&&p.line>0&&Number.isInteger(p.column)&&p.column>0),
    zero_model_visible:text.includes('尚未调用模型'),excerpt_as_text:!!excerpt&&!excerpt.hasSpan}))
}finally{await browser.close()}
