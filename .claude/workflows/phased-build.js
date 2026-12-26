export const meta = {
  name: 'phased-build',
  description: 'Build tickets of a .scratch map in fresh-context phases: tests, implement, nearby tests, review, reader, whole suite, finish',
  whenToUse: 'One wave of a map under .scratch/, on the user\'s go-ahead: args names the tickets, each with a worktree and its own .venv made beforehand',
  phases: [
    { title: 'Tests', detail: 'failing tests for the ticket' },
    { title: 'Implement', detail: 'make them pass' },
    { title: 'Nearby', detail: 'the tests near the change, then a fresh fixer per round of failures' },
    { title: 'Review', detail: 'review-standards and review-spec side by side, then a fixer', model: 'sonnet' },
    { title: 'Reader', detail: 'the beginner reader, only for a user-facing ticket, then a wording fixer', model: 'opus' },
    { title: 'Whole', detail: 'the whole suite at the pin and at the newest sqlglot tested' },
    { title: 'Finish', detail: 'the Answer and the commit, on a green suite' },
  ],
}

// The phased build (Build and CI, ticket 02): each phase of each ticket is a fresh `builder`
// subagent that reads only the ticket sections it needs and hands back short JSON, so the
// coordinator reads only these handbacks, never a transcript. Ported from EDA_Helper's
// phased-build.js with this repo's seven phases (.scratch/build-and-ci/map.md, Q6 and Q8).
//
// args: { tip, scratch, effort, tag, wholeLater, tickets: [{ n, file, worktree, userFacing, from }] }
// - tip: the commit every ticket's worktree was cut from; each diff is taken against it.
// - scratch: a folder outside the repo for the build's files, as a drive path (C:/...).
// - effort: the map's folder name under .scratch/, as 'build-and-ci'.
// - tag: the commit messages' tag, as 'bci'.
// - wholeLater: true when several tickets land together: each is committed on the tests near its
//   change, and the coordinator runs the whole suite once, after they are merged.
// - tickets: n is the ticket's number as written ('04'); file its path in the repo; worktree
//   the worktree's path, made beforehand with its own .venv (never a link); userFacing true
//   when the ticket says `User-facing: yes`; from the phase a stopped build resumes at
//   ('implement', 'nearby', 'review', 'reader', 'whole' or 'finish'), its earlier phases'
//   work already in the worktree; omitted, it starts at 'tests'.
// Tickets run side by side through pipeline(), so pass only tickets that share no file (the
// map's "Who owns which file") and whose Blocked by are merged. The script never merges or
// pushes: it hands back each ticket's commit and what only the user can decide.
const { tip, scratch, effort, tag, wholeLater } = args
const MAP = `.scratch/${effort}/map.md`
const PYTHON = '.venv/Scripts/python'

const folderOf = (t) => `${scratch}/t${t.n}`

const RULES = (t) => `You build ONE PHASE of ticket ${t.n}, \`${t.file}\`, of the map \`${MAP}\`, in
the git worktree \`${t.worktree}\`, as your agent definition says. Start every Bash command with
\`cd "${t.worktree}" && \`. Run Python as \`${PYTHON}\`. Your scratch files go in \`${folderOf(t)}\`.
Earlier phases' work is \`git diff ${tip}\` and \`git status\`; their notes are under the ticket's
\`## Comments\`. After creating a file, run \`git add -N <file>\` so the diff shows it.`

// A suite run's handback.
const SUITE = {
  type: 'object',
  properties: {
    passed: { type: 'boolean' },
    summary: { type: 'string', description: "pytest's summary line" },
    snapshotOnly: { type: 'boolean', description: "true when every failure is the snapshot's: a text tests/snapshot/known*.txt doesn't know" },
    failures: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          test: { type: 'string', description: 'the node id' },
          error: { type: 'string', description: 'the assertion or error, at most 6 lines' },
        },
        required: ['test', 'error'],
      },
    },
    snapshotWritten: { type: 'boolean', description: 'true when this run wrote a snapshot again with SNAPSHOT_WRITE=1' },
  },
  required: ['passed', 'summary', 'failures'],
}

// A phase's handback.
const NOTE = {
  type: 'object',
  properties: {
    summary: { type: 'string', description: 'what this phase did, at most 120 words' },
    outsideFiles: { type: 'array', items: { type: 'string' }, description: 'each edit outside Files left undone, with why' },
    blocked: { type: 'boolean', description: 'true when a failure is left that only an edit you may not make would fix' },
  },
  required: ['summary', 'outsideFiles'],
}

// A reviewer's handback: its findings, under 400 words in all.
const REVIEW = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          where: { type: 'string', description: 'the file and line or hunk' },
          finding: { type: 'string', description: 'what is wrong, citing the rule or the spec line' },
        },
        required: ['where', 'finding'],
      },
    },
  },
  required: ['findings'],
}

// The beginner reader's handback.
const READING = {
  type: 'object',
  properties: {
    report: { type: 'string', description: 'the whole report, as your agent definition writes it' },
    stops: { type: 'integer', description: 'how many places you had to stop and study' },
  },
  required: ['report', 'stops'],
}

// The finish's handback.
const DONE = {
  type: 'object',
  properties: {
    commit: { type: 'string', description: 'the commit hash, or "none"' },
    summary: { type: 'string', description: 'what the ticket changed, at most 150 words' },
    tests: { type: 'string', description: 'the whole-suite summary at the pin and at the newest sqlglot' },
    outsideFiles: { type: 'array', items: { type: 'string' } },
    forUser: { type: 'array', items: { type: 'string' }, description: 'anything only the user can decide' },
  },
  required: ['commit', 'summary', 'tests', 'outsideFiles', 'forUser'],
}

// The test files near the ticket's change, written to nearby.txt: each test file it changed or
// added, each test file that imports a module it changed or added, and tests/repo.
const nearbyFiles = (t) => {
  const dir = folderOf(t)
  return `{ git diff --name-only ${tip}; git ls-files --others --exclude-standard; } | sort -u > "${dir}/changed.txt" && ` +
    `{ grep -E '(^|/)test_[^/]*\\.py$' "${dir}/changed.txt"; ` +
    `for stem in $(grep -E '\\.py$' "${dir}/changed.txt" | grep -vE '(^|/)(test_[^/]*|__init__)\\.py$' | sed -E 's#^.*/##; s#\\.py$##'); do ` +
    `grep -rlE "(import|from) [^#]*\\b\${stem}\\b" tests --include='test_*.py'; done; echo tests/repo; } ` +
    `| sort -u | while read -r f; do if [ -e "$f" ]; then echo "$f"; fi; done > "${dir}/nearby.txt"`
}

// The newest sqlglot the Toolbox is tested on, engine.py's _NEWEST_TESTED, installed once into
// the ticket's scratch folder (a `pip install --target` copy) and put first on PYTHONPATH.
const newestOnPath = (t) => {
  const dir = folderOf(t)
  return `newest=$(${PYTHON} -c "from sqlglot_composer.sql_builder.core.engine import _NEWEST_TESTED as v; print('.'.join(map(str, v)))" | tr -d '\\r') && ` +
    `{ [ -d "${dir}/sqlglot-$newest/sqlglot" ] || ${PYTHON} -m pip install -q --disable-pip-version-check --no-deps --target "${dir}/sqlglot-$newest" "sqlglot==$newest"; } && ` +
    `export PYTHONPATH="${dir}/sqlglot-$newest"`
}

// Each scope a suite phase runs: 'nearby' (the tests near the change, after implement), 'pin'
// and 'newest' (the whole suite, at sqlglot's pin and at the newest tested), and after a fix
// round 'failed' (only the tests the last run failed, by node id, on the same sqlglot).
// sqlglotAt is which sqlglot a run is on: 'pin' (the .venv's) or 'newest'.
const suiteCommand = (t, scope, sqlglotAt) => {
  const dir = folderOf(t)
  const pytest = `${PYTHON} -m pytest -q -p no:cacheprovider -rfE`
  const onSqlglot = sqlglotAt === 'newest' ? `${newestOnPath(t)} && ` : ''
  if (scope === 'nearby') return `${nearbyFiles(t)} && ${pytest} $(cat "${dir}/nearby.txt")`
  if (scope === 'failed') return `${onSqlglot}${pytest} $(cat "${dir}/failed.txt")`
  return `${onSqlglot}${pytest}`
}

// A fingerprint of the ticket's code and tests (its change, leaving out .scratch, where its
// notes are), so a scope is skipped when nothing it tests has changed since it last passed.
const fingerprint = (t) => `git -C "${t.worktree}" diff ${tip} -- . ':!.scratch' | sha1sum | cut -c1-40`

// The shell line a suite phase runs: skips a scope whose last green run saw this same code,
// and records the code's fingerprint on each green run of a whole scope.
const runCommand = (t, scope, sqlglotAt) => {
  const dir = folderOf(t)
  const greenFile = `${dir}/green-${scope}.txt`
  const run = `( ${suiteCommand(t, scope, sqlglotAt)} ) > "${dir}/suite.txt" 2>&1; code=$?; echo "exit $code" >> "${dir}/suite.txt"; ` +
    `if [ $code = 0 ] && [ ${scope} != failed ]; then ${fingerprint(t)} > "${greenFile}"; fi`
  return `cd "${t.worktree}" && mkdir -p "${dir}" && ` +
    `if [ -f "${greenFile}" ] && [ "$(${fingerprint(t)})" = "$(cat "${greenFile}")" ]; then ` +
    `echo "unchanged since this scope last passed: skipped" > "${dir}/suite.txt"; echo "exit 0" >> "${dir}/suite.txt"; ` +
    `else ${run}; fi; true`
}

const SNAPSHOT = `If every failure is the snapshot's (\`tests/snapshot/known*.txt\`: a text no test made,
or one the snapshot doesn't know), run the same line again with \`SNAPSHOT_WRITE=1\` set, report
that run, and set snapshotWritten. Otherwise never set SNAPSHOT_WRITE.`

// Runs one scope and reports. `phase` is the progress group: 'Nearby' or 'Whole', which a
// 'failed' run after a fix round keeps.
async function runSuite(t, scope, sqlglotAt, phase) {
  const whole = scope === 'pin' || scope === 'newest'
  return agent(`${RULES(t)}

This phase only runs tests and reports; change nothing${whole ? ' but a snapshot, as below' : ''}.${whole ? `
First, if \`git -C "${t.worktree}" status --porcelain\` shows anything, commit it all as
\`wip(${tag}): ${t.n}\` (\`git add -A && git commit -q -m ...\`): some tests build main from HEAD,
and fail on work not yet committed. The finish phase folds the wip commits into one.` : ''} Run this
line in the foreground with the longest timeout Bash allows; if the tool moves it to the
background, wait for its completion notice without checking on it, then read the file:
\`${runCommand(t, scope, sqlglotAt)}\`
The last line of \`${folderOf(t)}/suite.txt\` holds pytest's exit code: 0 is a pass, whatever else
the output shows (a scope skipped because nothing it tests changed since it passed says so).
On a fail, list the FAILED and ERROR lines (\`grep -E "^(FAILED|ERROR)"\`) and read each one's
assertion. Report every failing test, and write their node ids, one per line, to
\`${folderOf(t)}/failed.txt\`. A teardown error that says the snapshot doesn't know a text is no
failure to list while others are: leave those out of both, and give their count in summary.${whole ? `\n${SNAPSHOT}` : ''}`,
    { label: `${scope === 'failed' ? `failed at ${sqlglotAt}` : scope} ${t.n}`, phase, schema: SUITE, model: 'sonnet', effort: 'low', agentType: 'builder' })
}

// Per ticket: its fix rounds, whether a fixer was blocked, whether a snapshot was written, and
// the maintainer agents' runs, for the ledger.
const state = {}
const stateOf = (t) => (state[t.n] ??= { fixRounds: 0, blocked: false, snapshotWritten: false, maintainerRuns: [] })

// At most 3 fix rounds a ticket over the whole build, and none after a fixer is blocked: a
// failure only an outside edit fixes goes to the maintainer, not to another fresh fixer.
const MAX_FIX_ROUNDS = 3

// Runs the scope; after each fix round, only the tests that failed run again, on the same
// sqlglot, and once they pass the whole scope runs again, to catch anything a fix broke
// elsewhere. Only a run of the whole scope counts as its pass.
async function suiteUntilGreen(t, scope, sqlglotAt) {
  const phase = scope === 'nearby' ? 'Nearby' : 'Whole'
  let result = await runSuite(t, scope, sqlglotAt, phase)
  for (;;) {
    if (result?.snapshotWritten) stateOf(t).snapshotWritten = true
    // A text the snapshot doesn't know yet is written by the whole-suite phase: no fixer is needed.
    if (scope === 'nearby' && result?.snapshotOnly) return { ...result, passed: true }
    if (!result || result.passed || stateOf(t).blocked || stateOf(t).fixRounds >= MAX_FIX_ROUNDS) return result
    stateOf(t).fixRounds += 1
    const round = stateOf(t).fixRounds
    log(`ticket ${t.n}: ${result.failures.length} failing in ${scope}, fix round ${round} of ${MAX_FIX_ROUNDS}`)
    const note = await agent(`${RULES(t)}

PHASE: FIX. Fix the failing tests below, nothing else. Find each failure's cause in the
ticket's change (\`git diff ${tip}\`) and fix the code, or the test where the ticket's new
behaviour makes the old expectation wrong.${sqlglotAt === 'newest' ? ` They fail at the newest sqlglot the Toolbox is tested on:
run them with \`${newestOnPath(t)} && \` before pytest.` : ''} Run only those tests again, by node id,
until they pass. A text the snapshot doesn't know is no failure of yours: the whole-suite phase
writes it, so don't look into those or compare them with other code. Never weaken a test the tests phase wrote (its diff:
\`${folderOf(t)}/tests-phase.diff\`) to make it pass: no loosened assertion, deleted test or case,
or wider tolerance. If such a test is right, fix the code; if it is truly wrong, say why in one
line under the ticket's Comments. If a failure is left that only an edit you may not make would
fix, set blocked and say which edit.

${result.failures.map((f) => `- ${f.test}: ${f.error}`).join('\n')}`,
      { label: `fix ${t.n} r${round}`, phase, schema: NOTE, agentType: 'builder' })
    if (note?.blocked) {
      stateOf(t).blocked = true
      log(`ticket ${t.n}: blocked, for the maintainer: ${note.summary}`)
      return result
    }
    const failedAgain = await runSuite(t, 'failed', sqlglotAt, phase)
    // Only a whole run may write the snapshot, so failures left that are all the snapshot's
    // send a whole scope round again, where the snapshot is written.
    const wholeAgain = failedAgain?.passed || (failedAgain?.snapshotOnly && scope !== 'nearby')
    result = wholeAgain ? await runSuite(t, scope, sqlglotAt, phase) : failedAgain
  }
}

// A maintainer agent's run, for the ledger (tools/eval_runs.py record --pipeline maintainer).
// The script sees neither an agent's tokens nor its seconds, so the coordinator fills those
// two from the run's figures for the agent with this label. `opened` is how many findings or
// stops it reported, and `noun` what one of them is.
const recordRun = (t, task, label, model, opened, noun = 'finding') => {
  stateOf(t).maintainerRuns.push({
    label,
    command: `${PYTHON} tools/eval_runs.py record --pipeline maintainer --role maintainer --task ${task} ` +
      `--round "${effort} ${t.n}" --commit <commit> --arm - --model ${model} --tokens <tokens> ` +
      `--seconds <seconds> --result "${opened ? `opened ${opened} ${noun}${opened === 1 ? '' : 's'}` : 'clean'}"`,
  })
}

const PHASES = ['tests', 'implement', 'nearby', 'review', 'reader', 'whole', 'finish']
const runsPhase = (t, phase) => PHASES.indexOf(t.from ?? 'tests') <= PHASES.indexOf(phase)

const results = await pipeline(
  args.tickets,

  (t) => !runsPhase(t, 'tests') ? { summary: "written earlier: see the ticket's Comments" } : agent(`${RULES(t)}

PHASE: TESTS. Read the ticket's Question, Settled, Done when and Files, the map's Notes, and the
\`## Answer\` and \`## Comments\` of each ticket it names, each by section. Write the failing tests
that pin what Settled and Done when ask, test-first as the \`tdd\` skill does: one behaviour per
test, through the public interface, on data the test makes. Run them: each must fail because the
behaviour is missing, not on a typo. Add one line to the ticket's Comments naming the tests and
the seam they test. Write no implementation. Last, save the tests' diff for later phases:
\`mkdir -p "${folderOf(t)}" && git diff ${tip} > "${folderOf(t)}/tests-phase.diff"\`.`,
    { label: `tests ${t.n}`, phase: 'Tests', schema: NOTE, agentType: 'builder' }),

  (tests, t) => !runsPhase(t, 'implement') ? tests : agent(`${RULES(t)}

PHASE: IMPLEMENT. The tests phase wrote failing tests (its note: ${tests?.summary ?? 'see Comments'}).
Read the ticket's Settled and Files. Implement the ticket so they pass, following
\`docs/agents/standards.md\`, reading only the sections you need. Run only the tests the tests phase
wrote (their node ids, from \`${folderOf(t)}/tests-phase.diff\`) until they pass. Add one line to
the ticket's Comments on what you built and any choice the ticket left open.`,
    { label: `implement ${t.n}`, phase: 'Implement', schema: NOTE, agentType: 'builder' }),

  async (_, t) => ({ nearby: runsPhase(t, 'nearby') ? await suiteUntilGreen(t, 'nearby', 'pin') : null }),

  async (prior, t) => {
    if (!runsPhase(t, 'review')) return prior
    const diff = `\`git -C "${t.worktree}" diff ${tip}\` (the ticket's whole change; new files show through git add -N)`
    const [standards, spec] = await parallel([
      () => agent(`Review the change ${diff} against this repo's standards, \`docs/agents/standards.md\`,
in the worktree \`${t.worktree}\`. Report each place it breaks a documented standard, citing the
rule; skip what ruff and \`tests/repo/test_standard.py\` hold. Under 400 words in all.`,
        { label: `standards ${t.n}`, phase: 'Review', schema: REVIEW, model: 'sonnet', agentType: 'review-standards' }),
      () => agent(`Review the change ${diff} against its spec: the ticket \`${t.worktree}/${t.file}\`, read
with its map \`${t.worktree}/${MAP}\` and the tickets it names. Report requirements missing,
partial or done wrongly, and behaviour not asked for, quoting the spec line for each; and any
test the tests phase wrote (\`${folderOf(t)}/tests-phase.diff\`) that was later loosened or removed,
quoting both versions. Under 400 words in all.`,
        { label: `spec ${t.n}`, phase: 'Review', schema: REVIEW, model: 'sonnet', agentType: 'review-spec' }),
    ])
    const found = (review) => (review?.findings ?? []).map((f) => `- ${f.where}: ${f.finding}`).join('\n') || '(none)'
    if (!standards || !spec) log(`ticket ${t.n}: a reviewer gave nothing back; its review is missing`)
    if (standards) recordRun(t, 'code-review-standards', `standards ${t.n}`, 'sonnet', standards.findings.length)
    if (spec) recordRun(t, 'code-review-spec', `spec ${t.n}`, 'sonnet', spec.findings.length)
    if (standards && spec && !standards.findings.length && !spec.findings.length) return { ...prior, review: 'clean' }
    const fixed = await agent(`${RULES(t)}

PHASE: REVIEW FIXES. Two reviewers read the ticket's change. Fix each finding that holds; answer
each you decline in one line under the ticket's Comments, with why. Run only the tests you
touch, by node id.

## Standards
${found(standards)}

## Spec
${found(spec)}`, { label: `review fixes ${t.n}`, phase: 'Review', schema: NOTE, agentType: 'builder' })
    return { ...prior, review: fixed }
  },

  async (prior, t) => {
    if (!t.userFacing || !runsPhase(t, 'reader')) return prior
    const reading = await agent(`Read what a user sees that ticket ${t.n} (\`${t.worktree}/${t.file}\`) changes,
in the worktree \`${t.worktree}\`; the change is \`git -C "${t.worktree}" diff ${tip}\`. Read the
changed docstrings, refusals, printouts and docs as your agent definition says, and report every
place you had to stop and study.`,
      { label: `reader ${t.n}`, phase: 'Reader', schema: READING, model: 'opus', agentType: 'beginner-reader' })
    if (reading) recordRun(t, 'beginner-reader', `reader ${t.n}`, 'opus', reading.stops, 'stop')
    const fixed = await agent(`${RULES(t)}

PHASE: WORDING. Save the beginner reader's report below verbatim as
\`.scratch/${effort}/reports/${t.n}-beginner-reader.md\` and link it from the ticket's Comments. Fix
its small wording stops yourself. A fix that would change what a sentence claims you leave undone
and list in outsideFiles as "for the user: ...". Run only the tests you touch, by node id.

${reading?.report ?? '(no report)'}`, { label: `wording ${t.n}`, phase: 'Reader', schema: NOTE, agentType: 'builder' })
    return { ...prior, reader: fixed }
  },

  async (prior, t) => {
    if (wholeLater || !runsPhase(t, 'whole')) return { ...prior, pin: null, newest: null }
    const notRun = (why) => ({ passed: false, summary: why, failures: [] })
    if (stateOf(t).blocked) {
      const blockedHere = notRun('not run: a fixer was blocked; see its note in the ticket')
      return { ...prior, pin: blockedHere, newest: blockedHere }
    }
    const pin = (await suiteUntilGreen(t, 'pin', 'pin')) ?? notRun('the run gave nothing back')
    if (!pin.passed) return { ...prior, pin, newest: notRun('not run: the suite at the pin did not pass') }
    const newest = (await suiteUntilGreen(t, 'newest', 'newest')) ?? notRun('the run gave nothing back')
    return { ...prior, pin, newest }
  },

  async (prior, t) => {
    const suitePassed = !runsPhase(t, 'whole') ||
      (wholeLater ? prior?.nearby?.passed !== false && !stateOf(t).blocked : prior?.pin?.passed && prior?.newest?.passed)
    const ran = wholeLater
      ? 'The tests near the change passed; the whole suite runs once, after this wave is merged, so say so in the Answer'
      : 'The whole suite passed at the pin and at the newest sqlglot tested'
    const snapshot = stateOf(t).snapshotWritten
      ? ' A suite run wrote a snapshot again with SNAPSHOT_WRITE=1: the commit message says so, and forUser names it.'
      : ''
    return agent(`${RULES(t)}

PHASE: FINISH. ${suitePassed
      ? `${ran}.${snapshot}
Check the ticket's Comments answer every review finding. Write the ticket's \`## Answer\`: what it
built, and each Done when line that still waits on something, with what. Set \`Status: resolved\`
only when every Done when line holds; otherwise leave it and name what remains in forUser. Leave
the map's Decisions so far to the coordinator. Then fold any \`wip(\` commits back with \`git reset --soft\` to the
last commit that isn't one, and stage everything with \`git add -A\`. The commit hook reads the main
checkout, not this worktree, so check this worktree's own files yourself:
\`${PYTHON} -m pytest -n 0 tests/repo/test_local_paths.py\` must pass. Then commit, in a command of its
own and never --no-verify, the message \`feat(${tag}): ${t.n} <the ticket's title> (${effort} ticket ${t.n})\`
with a body in the repo's style, ending with the line
\`Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>\`. Report the commit hash.`
      : `The tests did NOT pass (near the change: ${prior?.nearby?.summary ?? '?'}; the whole suite at the
pin: ${prior?.pin?.summary ?? 'not run'}; at the newest: ${prior?.newest?.summary ?? 'not run'}).
Do not commit. Report commit as "none" and say in summary what still fails.`}
Gather from the ticket's Comments every outside edit made or left undone, and anything only the
user can decide.`, { label: `finish ${t.n}`, phase: 'Finish', schema: DONE, agentType: 'builder' })
  },
)

return results.map((r, i) => {
  const t = args.tickets[i]
  const s = stateOf(t)
  return {
    ticket: t.n,
    fixRounds: s.fixRounds,
    blocked: s.blocked,
    snapshotWritten: s.snapshotWritten,
    maintainerRuns: s.maintainerRuns,
    ...(r ?? { commit: 'none', summary: 'dropped: a phase threw', tests: '', outsideFiles: [], forUser: [] }),
  }
})
