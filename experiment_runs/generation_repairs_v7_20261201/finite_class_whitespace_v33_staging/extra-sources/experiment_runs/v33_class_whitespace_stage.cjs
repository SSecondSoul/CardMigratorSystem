// In-memory development delta over the frozen class contract analyzer.
// Physical source-ordered class strings, not DOM comparison canonicalization.
const fs=require('fs'),path=require('path'),vm=require('vm'),{createRequire}=require('module');
const filename=path.resolve(__dirname,'../migration_system/engine/migration_pipeline/utils/class_binding_semantics.cjs');
const fromEngine=createRequire(filename);
let implementation=fs.readFileSync(filename,'utf8');
const before="if(terms&&(finiteMatched||sig&&JSON.stringify(sig)===JSON.stringify(expected)))mapped_bindings.push(row.id+path+'@class');";
if(implementation.split(before).length!==2)throw Error('class_finite_branch_changed_review_required');
const after=`if(terms&&(finiteMatched||sig&&JSON.stringify(sig)===JSON.stringify(expected))){
       mapped_bindings.push(row.id+path+'@class');
       if(p?.value&&row.editable!==false)try{
        const raw=p.value.loc.source,quote=raw[0];
        const left=sourceStatic?t.binaryExpression('+',t.stringLiteral(sourceStatic+' '),src):src;
        const tree=finiteClass(left,allowed);
        const emit=n=>n.text!==undefined?t.stringLiteral(n.text.trim()):t.conditionalExpression(t.cloneNode(n.test,true),emit(n.yes),emit(n.no));
        const replacement=tree?'{{'+print(emit(tree))+'}}':null;
        if(replacement&&replacement!==value&&['"',"'"].includes(quote)&&raw.at(-1)===quote
          &&raw.slice(1,-1)===value&&!/[&\\\\]/.test(value)&&!replacement.includes(quote)){
         const start=row.offset+p.value.loc.start.offset+1;
         edits.push({start,end:start+value.length,text:replacement});
         finding('source_class_binding_not_landed',row.id+path+'@class','Source class map conditions/tokens match, but target string whitespace is not Source-normalized.');
         changes.push('source_ordered_class_string_normalization_v33');
         proofs.push({location:row.id+path+'@class',proof:'source_ordered_finite_class_string_leaves',
           conditions_tokens_and_scope_proven:true,dom_metric_filtering:false,public_methods_changed:false});
        }
       }catch(_){/* Unknown finite source/target scope stays unchanged. */}
      }`;
implementation=implementation.replace(before,after);
const clean=`function __sourceClassCanonicalNode(n){return Array.isArray(n)?n.map(__sourceClassCanonicalNode):n&&typeof n==='object'?Object.fromEntries(Object.entries(n)
 .filter(([k])=>!['loc','start','end','extra','leadingComments','trailingComments','innerComments'].includes(k))
 .map(([k,v])=>[k,__sourceClassCanonicalNode(v)])):n;}
`;
const printer="const print=n=>generate(n,{compact:true,comments:false,jsescOption:{quotes:'single'}}).code;";
if(implementation.split(printer).length!==2)throw Error('class_printer_changed_review_required');
implementation=implementation.replace(printer,clean+printer.replace('generate(n,','generate(__sourceClassCanonicalNode(n),'));
const moduleBox={exports:{}};
vm.runInNewContext(implementation,{require:fromEngine,module:moduleBox},{filename,timeout:1000});
module.exports=moduleBox.exports;
if(require.main===module){const input=JSON.parse(fs.readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(module.exports.analyze(input)));}
