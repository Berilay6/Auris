---
name: auris-task
description: Take one Auris Jira task (SCRUM-xx) from start to finish - learn what the linked earlier tasks did, restate the task, plan with tests and an acceptance checklist, implement step by step, verify, record decisions with /note, suggest one commit, and write the Jira handoff note. Runs only when a user types /auris-task.
argument-hint: "SCRUM-<n>"
disable-model-invocation: true
---

# /auris-task: finish one Jira task

Task key: $ARGUMENTS (if empty, ask for it; also accept a bare number like `12`).

Jira: site `auris-traffic-sim.atlassian.net`, cloudId
`57ca0dc6-0aa3-41de-80ed-0f919fc5be8a`, project `SCRUM`.

Talk to the user in Turkish, in plain words. The user may not be an
infrastructure expert: explain terms the first time you use them. Code,
comments, commit messages after the key, and file contents stay in English
unless the file is already Turkish (docs, READMEs).

The flow has phases 0–8. **Never skip an approval gate (marked ⛔).** Never
commit, push, change the Jira status or edit the auris-notes files yourself.

The task ends with one commit. The closing order is fixed:
**verify → decisions and `/note` → commit → handoff note.**

## Phase 0: Set up

1. `git status` and `git branch --show-current`. If there are uncommitted
   changes that are not part of this task, tell the user and ask how to
   proceed before touching anything.
2. Read `.claude/skills/auris-notes/SKILL.md`. You will read the notes for the
   code paths you touch in Phase 3.

## Phase 1: Learn what came before

1. Fetch the task: `getJiraIssue` (`view: "evidence"`) and its comments.
   The description normally has the sections `Amaç`, `Yapılacaklar`,
   `Bitti sayılır` (acceptance criteria), `Bağımlılık`, `Referans`.
2. Collect the predecessor tasks:
   - issue links of type "is blocked by" and "relates to",
   - every `SCRUM-<n>` named in `Bağımlılık` or elsewhere in the description,
   - the parent epic and its other issues that are done or in review,
   - the tasks behind the latest commits on the files the task will touch
     (`git log -5 --format="%h %s" -- <path>`), once the files are known.
3. Start the `auris-task-reader` agent with the predecessor keys and the target
   key, asking for its report plus "Hedef task'ı nasıl etkiler". With more than
   three predecessors, start one reader per two or three keys in parallel.
4. Show the user a short **"Önceki işler"** summary: for each predecessor what
   was built, which files and formats this task depends on, decisions in
   force, and known gaps. Point out anything that conflicts with this task.
   Ask whether anything is unclear before moving on.

If a predecessor is not finished, say what is missing and ask whether to wait,
work around it, or continue with a stub.

## Phase 2: Understand the task ⛔

Write, in your own words:
- **Amaç:** what the task is for and who uses the result.
- **Kapsam içi / kapsam dışı:** what this task delivers, and what belongs to
  other tasks (name them if you know them).
- **Kabul kriterleri:** each item of `Bitti sayılır`, rewritten so that it
  can be checked (for example "komut X çalışınca Y dosyası oluşur ve Z içerir").
- **Belirsizlikler:** questions that change what you build. Ask them with
  AskUserQuestion. Do not plan around a guess.

Wait until the user confirms this understanding.

## Phase 3: Plan ⛔

Read the auris-notes rules for every code path the plan touches, and for every
module the new code uses. Look at nearby code to copy its folder layout,
naming and style. Then present the plan:

1. **Adımlar.** Numbered, small enough to review one at a time. For each step:
   what changes, which files (new / changed), and its tests.
2. **Kütüphane ve kalıplar.** Prefer a well-known library or pattern over
   hand-written code, as long as it stays inside the task (for example FastAPI
   dependency injection, Pydantic models, Celery tasks, `sumolib` for reading
   SUMO networks, `pathlib` and atomic writes from `auris.storage`). For each
   choice say what it is and why. A new dependency needs: name, pinned
   version, license, which `backend/requirements/*.txt` file, and a line in
   `THIRD_PARTY_NOTICES.md`. Do not add a dependency for something a few
   lines of standard library can do.
3. **Testler.** For each step:
   - **Unit tests** for every new or changed backend module, in
     `backend/tests/unit/<module>/test_<file>.py` mirroring `backend/auris/`.
   - **Integration tests** when the step joins two parts (API ↔ storage,
     worker ↔ SUMO, parser ↔ real SUMO output) in `backend/tests/integration/`,
     marked `@pytest.mark.integration`.
   - Use pytest patterns already in the repo: the `auris_data_dir` fixture
     (temporary data folder, never the real one), `tmp_path`,
     `pytest.mark.parametrize`, FastAPI `TestClient`, calling a Celery task's
     function directly, small sample files in `backend/tests/fixtures/`.
     Tests must be deterministic (fixed SUMO seed) and offline.
4. **Kabul kontrol listesi.** A table: criterion → how it is checked
   (test name, or a manual check with the exact command) → expected evidence.
   Every `Bitti sayılır` item has a row.
5. **Uyulan kurallar.** The auris-notes rules that apply.
6. **Riskler ve açık noktalar.**

Rules for the plan:
- Stay inside the task. If you notice a needed change outside it, list it
  under "Kapsam dışı öneriler" instead of doing it.
- Everything runs in Docker. Do not ask the user to install Python, SUMO or
  other tools on their computer.
- Follow the existing structure; do not reorganise code you do not need to.

Wait for approval. If the user changes the plan, show the updated plan.

## Phase 4: Implement step by step

For each step of the approved plan:
1. Make the change and write its tests.
2. Run the related tests:
   `docker compose run --rm auris-tests <test paths> -v`.
   If `requirements/` changed, first `docker compose build auris-backend`.
   SUMO commands run in `auris/worker:latest` (see `docs/data-layout.md`).
3. Report in a few lines: what changed, test result, anything unexpected.
   Do not suggest a commit message here: the task is committed once, in
   Phase 7.
4. Ask whether to continue to the next step.

If a step needs something the plan did not foresee, stop and ask before
changing the plan. If a test fails and the cause is outside the task, report
it instead of patching unrelated code.

## Phase 5: Verify ⛔

1. Run the whole suite and the linter:
   `docker compose run --rm auris-tests` and
   `docker compose run --rm --entrypoint ruff auris-tests check --no-cache .`
   Old tests that now fail mean the task broke something: fix it or report it.
2. Walk the acceptance checklist. Run every check you can run and record the
   evidence (command, output excerpt, file path, numbers). Mark each row
   ✅ / ❌ / 👤 (needs the user, for example looking at the map in a browser).
3. Show the table. The task is finished only when the user confirms every row.

## Phase 6: Decisions and /note ⛔

1. List the decisions from this task that teammates must know (rules for
   code, file formats, ids, versions, test rules). For each: the decision,
   the reason, and the code folder it belongs to. Leave out personal setup
   and temporary steps.
2. Tell the user clearly: **"Commit'ten önce `/note` çalıştır."** `/note`
   finds these decisions in the chat, drafts the rule and the decision-log
   row, and asks for approval. The note files go into the same commit as the
   code.
3. If there are no decisions to record, say so and ask the user to confirm.
4. Wait until the user says `/note` is done (or confirms there is nothing to
   record). Do not move to the commit before that.

## Phase 7: Commit ⛔

1. Run `git status` and list every file of the task, including the
   auris-notes files that `/note` changed.
2. Suggest **one** commit message: `SCRUM-<n>: <short English summary>`,
   with a short body listing the main changes if the task has several steps.
3. Give the exact files to stage. **Do not commit.** The user commits.
4. Wait until the user says the commit is done, then read the hash with
   `git log -1 --format="%h %s"` for the handoff note.

## Phase 8: Handoff note ⛔

Draft the Jira comment below in Turkish and show it. Post it with
`addOrEditJiraIssueComment` only after approval. This note is the main input of
the next task's Phase 1 and of `/auris-sprint-summary`, so keep the headings
exactly as written.

```
## Devir notu: SCRUM-<n>

**Özet:** one or two sentences.
**Commit'ler:** <hashes> (<branch>)

### Ne yapıldı
- ...

### Dosyalar
| Dosya | Yeni/Değişti | Ne işe yarar | Neden |

### Kararlar
- decision – reason (recorded in auris-notes: yes/no)

### Testler
| Test dosyası | Neyi doğrular | Kullandığı veri |
Komut: `docker compose run --rm auris-tests <paths>`
Sonuç: <n passed> (<date>)

### Nasıl doğrulanır
| Kabul kriteri | Kontrol | Sonuç |

### Terimler
- **term:** one-sentence meaning in this project.

### Bilinen eksikler ve sonraki işler
- ...
```

Fill **Kararlar** from Phase 6 ("recorded in auris-notes: yes" for the ones
`/note` wrote) and **Commit'ler** from Phase 7.

Do not change the issue status. Offer to move it (for example to "İNCELEMEDE")
and do it only if the user says yes.

## Never

- Commit, push, merge, or change branches.
- Edit `.claude/skills/auris-notes/notes/` (that is `/note`'s job).
- Post to Jira or change an issue without approval.
- Put passwords, tokens or personal data into code, notes or Jira.
