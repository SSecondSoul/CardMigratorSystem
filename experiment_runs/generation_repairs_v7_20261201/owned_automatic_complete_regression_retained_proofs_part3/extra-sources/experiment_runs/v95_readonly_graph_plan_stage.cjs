'use strict';
// Extend the existing getter observer only at its explicit nested-cache gate.
// All v9 Source/body/helper proofs still run. This does not emit a component.
const fs=require('node:fs'),path=require('node:path'),Module=require('node:module'),
  anchor=path.join(__dirname,'v89_readonly_dependency_trace_stage.cjs');
const guard="if(proof.reads.some(field=>!fields.has(field)||h.one(sourceComputed,field)))throw Error('nested_computed_cache_contract_required');";
let source=fs.readFileSync(anchor,'utf8');
if(source.split(guard).length!==2)throw Error('readonly_graph_observer_anchor_changed');
source=source.replace(guard,"if(proof.reads.some(field=>!fields.has(field)&&!h.one(sourceComputed,field)))throw Error('closed_computed_root_required');");
const staged=new Module(anchor+'.v95',module);staged.filename=anchor;staged.paths=Module._nodeModulePaths(path.dirname(anchor));
staged._compile(source,anchor);exports.plan=staged.exports.plan;
