const fs=require('fs'),path=require('path'),assert=require('assert/strict');
const {analyze}=require('../migration_system/engine/migration_pipeline/utils/source_internal_key_domain_semantics.cjs');
const workspace=path.resolve(__dirname,'..');
const source=fs.readFileSync(path.join(workspace,'experiment_runs/real_system_experiment70_v6_20261130/inputs/049_TaskManager/TaskManager.vue'),'utf8');
const tests=[];
const test=(name,vue,expected,reason)=>{
  if(name!=='frozen-source-four-native-emitter-literals')assert.notEqual(vue,source,name+': mutation did not change the fixture');
  const result=analyze(vue);assert.equal(result.eligible,expected,name+': '+JSON.stringify(result.writers.map(row=>row.refusals))+' '+JSON.stringify(result.findings));
  if(reason)assert.ok(result.writers.some(row=>row.refusals.includes(reason))||result.findings.some(row=>row.reason===reason),name+': missing '+reason);
  tests.push({name,passed:true,eligible:result.eligible,refusals:result.writers.flatMap(row=>row.refusals),findings:result.findings});return result;
};
const positive=test('frozen-source-four-native-emitter-literals',source,true);
assert.deepEqual(positive.writers[0].keys,['autoSave','defaultView','notifications','syncInterval']);
const renamed=source.replace(/SettingsPanel/g,'PreferencesWidget').replace(/settings-panel/g,'preferences-widget')
  .replace(/updateSettings/g,'applyPreference').replace(/\bsettings\b/g,'preferences');
const renamedResult=test('renamed-method-component-binding-tag-and-record',renamed,true);
assert.equal(renamedResult.writers[0].method,'applyPreference');assert.equal(renamedResult.writers[0].field,'preferences');
test('unknown-child-emitted-key',source.replace("$emit('update', 'defaultView', $event.target.value)","$emit('update', $event.target.name, $event.target.value)"),false,'dynamic_emitted_key_or_forwarding');
test('unknown-child-event-name',source.replace("$emit('update', 'defaultView', $event.target.value)","$emit(eventName, 'defaultView', $event.target.value)"),false,'dynamic_emitted_event');
test('undeclared-child-event-fallthrough',source.replace("emits: ['update']","emits: ['other']"),false,'child_event_declaration_unproven');
test('native-implicit-event-key',source.replace('<settings-panel','<input'),false,'implicit_native_or_unknown_event_key');
test('parent-dynamic-forwarding-wrapper',source.replace('@update="updateSettings"','@update="(key, value) => updateSettings(key, value)"'),false,'dynamic_template_forwarding_or_writer_escape');
test('script-unknown-forwarding-key',source.replace('updateSettings(key, value) {','forwardUnknown(key, value) { this.updateSettings(key, value); },\n    updateSettings(key, value) {'),false,'dynamic_source_call_key');
test('writer-reference-escape',source.replace('updateSettings(key, value) {','leakWriter() { return this.updateSettings; },\n    updateSettings(key, value) {'),false,'writer_reference_escape');
test('parent-instance-escape',source.replace('updateSettings(key, value) {','leakInstance() { outside(this); },\n    updateSettings(key, value) {'),false,'source_reflective_component_access');
test('parent-dynamic-instance-member',source.replace('updateSettings(key, value) {','invokeUnknown(name) { this[name](); },\n    updateSettings(key, value) {'),false,'source_reflective_component_access');
test('non-data-key',source.replace("$emit('update', 'defaultView', $event.target.value)","$emit('update', 'missing', $event.target.value)"),false,'key_not_declared_ordinary_own_data');
test('prototype-key',source.replace("$emit('update', 'defaultView', $event.target.value)","$emit('update', '__proto__', $event.target.value)"),false,'key_not_declared_ordinary_own_data');
test('dotted-key',source.replace("$emit('update', 'defaultView', $event.target.value)","$emit('update', 'defaultView.value', $event.target.value)"),false,'key_not_declared_ordinary_own_data');
test('state-field-deletion',source.replace('updateSettings(key, value) {','removeSetting() { delete this.settings.autoSave; },\n    updateSettings(key, value) {'),false,'state_property_deletion');
test('unknown-root-replacement',source.replace('updateSettings(key, value) {','resetSettings(value) { this.settings=value; },\n    updateSettings(key, value) {'),false,'state_root_replacement_unproven');
test('record-reference-escape',source.replace('updateSettings(key, value) {','leakSettings() { return this.settings; },\n    updateSettings(key, value) {'),false,'state_record_alias_escape');
test('child-writes-parent-prop',source.replace("emits: ['update']","methods: { erase() { delete this.settings.autoSave; } }, emits: ['update']"),false,'child_mutates_parent_record');
test('child-record-escape',source.replace("emits: ['update']","methods: { leak() { return this.settings; } }, emits: ['update']"),false,'child_parent_record_escape');
test('registration-binding-escape',source.replace('// 主组件','outside(SettingsPanel);\n// 主组件'),false,'source_top_level_effect_unproven');
test('component-options-unknown-reference',source.replace('// 主组件','const leakedWidget=SettingsPanel;\n// 主组件'),false,'source_top_level_effect_unproven');
test('loop-shadows-writer',source.replace('<settings-panel','<settings-panel v-for="updateSettings in filters"'),false,'template_local_binding_collision');
test('dynamic-template-event-name',source.replace('@update="updateSettings"','@[eventName]="updateSettings"'),false,'parent_dynamic_event_binding');
test('state-descriptor-mutation',source.replace('updateSettings(key, value) {','sealSetting() { Object.defineProperty(this.settings, "autoSave", {get(){return false}}); },\n    updateSettings(key, value) {'),false,'state_descriptor_or_namespace_mutation');
test('JSON-shadow-in-replacement',source.replace('const data = JSON.parse(saved);','const JSON = externalJSON; const data = JSON.parse(saved);'),false,'state_root_replacement_unproven');
test('literal-internal-script-call',source.replace('updateSettings(key, value) {','setDefaults() { this.updateSettings("autoSave", true); },\n    updateSettings(key, value) {'),true);
test('key-parameter-reassigned',source.replace('updateSettings(key, value) {','updateSettings(key, value) { key="__proto__";'),false,'key_parameter_reassigned');
test('parent-template-record-escape',source.replace('@click="toggleTheme"','@click="outside(settings)"'),false,'state_template_reference_escape');
test('child-template-record-escape',source.replace("$emit('update', 'defaultView', $event.target.value)","outside(settings)"),false,'child_parent_record_template_escape');
test('native-JSON-namespace-write',source.replace('updateSettings(key, value) {','mutateJSON() { JSON.parse=outside; },\n    updateSettings(key, value) {'),false,'native_namespace_escape_or_mutation');
test('JSON-stringify-unknown-replacer',source.replace('JSON.stringify(data));','JSON.stringify(data, outside));'),false,'state_record_alias_escape');
test('source-writer-function-payload',source.replace('updateSettings(key, value) {','setUnknown() { this.updateSettings("autoSave", outside); },\n    updateSettings(key, value) {'),false,'source_writer_value_outside_ordinary_JSON');
test('child-unknown-payload',source.replace("$emit('update', 'defaultView', $event.target.value)","$emit('update', 'defaultView', outside)"),false,'child_emitted_value_outside_ordinary_JSON');
test('custom-event-native-modifier',source.replace('@update="updateSettings"','@update.native="updateSettings"'),false,'writer_event_modifiers_unproven');
const writerText=source.match(/updateSettings\(key, value\) \{[\s\S]*?\r?\n    \},/)[0];
const functionText='function'+writerText.slice('updateSettings'.length,-1);
const boundSource=source.replace(writerText,'updateSettings: boundPreferenceWriter,').replace('// 主组件','const boundPreferenceWriter='+functionText+';\n// 主组件');
const bound=test('program-const-function-binding',boundSource,true);assert.equal(bound.writers[0].function_binding.kind,'FunctionExpression');
test('program-function-binding-escape',boundSource.replace('// 主组件','const leakedWriter=boundPreferenceWriter;\n// 主组件'),false);
test('bound-lifecycle-hidden-dynamic-call',source.replace('mounted() {','mounted: boundMount, dormantMount() {')
  .replace('// 主组件','const boundMount=function(k){this.updateSettings(k,true);};\n// 主组件'),false,'dynamic_source_call_key');
test('child-bound-lifecycle',source.replace("emits: ['update']","created: boundChildCreated, emits: ['update']")
  .replace('// 主组件','const boundChildCreated=function(){this.$emit("update","autoSave",true);};\n// 主组件'),false,'source_top_level_effect_unproven');
test('sibling-script-parent-reflection',source.replace("getPriorityLabel(priority) {","getPriorityLabel(priority) { this.$parent.updateSettings(priority,true);"),false,'source_reflective_component_access');
test('sibling-template-parent-reflection',source.replace("@click=\"$emit('toggle', task.id)\"","@click=\"$parent.updateSettings(task.id,true)\""),false,'source_reflective_component_access');
test('unknown-top-level-effect-in-const',source.replace('// 主组件','const sideEffect=outside();\n// 主组件'),false,'source_top_level_effect_unproven');
test('root-prop-data-collision',source.replace("name: 'TaskManager',","name: 'TaskManager', props:['settings'],"),false,'ordinary_own_data_root_unproven');
test('source-accessor-state-initializer',source.replace("defaultView: 'list',","get defaultView(){return 'list'},"),false,'ordinary_own_data_root_unproven');
test('other-object-root-dynamic-assignment',source.replace("isDarkMode: false,","otherConfig:{a:1},isDarkMode: false,")
  .replace('updateSettings(key, value) {','writeOther(key){this.otherConfig[key]=true;},\n    updateSettings(key, value) {'),false,'source_dynamic_assignments_not_covered');
test('framework-instance-reflection-global',source.replace('updateSettings(key, value) {','reflectInstance(){Vue.getCurrentInstance().proxy.updateSettings(unknownKey,true);},\n    updateSettings(key, value) {'),false,'unknown_source_global_dependency');
test('DOM-instance-discovery',source.replace('updateSettings(key, value) {','reflectDOM(){document.querySelector("main").__vueParentComponent.proxy.updateSettings(unknownKey,true);},\n    updateSettings(key, value) {'),false,'source_reflective_component_access');
test('JSON-parse-reviver-is-not-ordinary-JSON',source.replace("JSON.parse(saved)", "JSON.parse(saved, (key,value)=>value)"),false,'state_root_replacement_unproven');
test('created-DOM-node-instance-discovery',source.replace('updateSettings(key, value) {','discover(){document.createElement("a").ownerDocument.querySelector("main").__vueParentComponent.proxy.updateSettings(unknown,true);}, updateSettings(key, value) {'),false,'source_reflective_component_access');
test('ordinary-defaultView-data-member-is-not-window-reflection',source.replace('updateSettings(key, value) {','readView(){return this.settings.defaultView;}, updateSettings(key, value) {'),true);
const report={contract:'v38_source_key_domain_regression',production_changes:true,tests:tests.length,passed:tests.filter(row=>row.passed).length,
  positive,renamed:renamedResult,cases:tests};

console.log(JSON.stringify({tests:report.tests,passed:report.passed,source_keys:positive.writers[0].keys,production_scope_boundaries:positive.production_scope_boundaries},null,2));


