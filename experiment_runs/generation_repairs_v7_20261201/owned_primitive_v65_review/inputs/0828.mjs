// Independent, in-memory proposal: do not mutate the frozen production tree.
// Reuse the existing registered-child proof and edit generation; widen only
// its inert placeholder predicate to cover nonempty plain literal objects.
import fs from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {createRequire} from 'node:module'

export const repository = new URL('../', import.meta.url)
export const require = createRequire(new URL('../package.json', import.meta.url))
export const delta = {
  before: 'const copyPlaceholder=(n,name)=>t.isNullLiteral(n)||t.isObjectExpression(n)&&!n.properties.length||propRead(n,name)',
  after: 'const copyPlaceholder=(n,name)=>safe(n)&&literal(n)||t.isNullLiteral(n)||t.isObjectExpression(n)&&!n.properties.length||propRead(n,name)'
}

export async function loadProposal() {
  const baselineText = await fs.readFile(new URL('../migration_system/browser/inline-initial-state.mjs', import.meta.url), 'utf8')
  if (baselineText.split(delta.before).length !== 2) throw Error('placeholder_predicate_changed_review_required')
  const stagedText = baselineText.replace(delta.before, delta.after)
  const load = async text => (await import('data:text/javascript;base64,' + Buffer.from(text).toString('base64'))).inlineInitialStateEdits
  const [baseline, staged] = await Promise.all([load(baselineText), load(stagedText)])
  const sha = text => createHash('sha256').update(text).digest('hex')
  return {baseline, staged, baselineSha256:sha(baselineText), stagedSha256:sha(stagedText)}
}

export function applyEdits(code, edits) {
  const ordered = [...edits].sort((a,b) => b.start-a.start || b.end-a.end)
  for (let i=1;i<ordered.length;i++) if (ordered[i].end>ordered[i-1].start) throw Error('overlapping_edits')
  for (const edit of ordered) code=code.slice(0,edit.start)+edit.replacement+code.slice(edit.end)
  return code
}
