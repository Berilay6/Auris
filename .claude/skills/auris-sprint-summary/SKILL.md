---
name: auris-sprint-summary
description: End-of-sprint guide for the Auris team - collects every task of a Jira sprint, its handoff note, commits and files, runs the tests, and writes docs/sprints/sprint-<N>.md (big picture, file map, tests, glossary, open issues) so every teammate understands the whole project. Runs only when a user types /auris-sprint-summary.
argument-hint: "<sprint number or name, e.g. 1 or \"S1 - Ortam ve Temel\"> (empty: the active sprint)"
disable-model-invocation: true
---

# /auris-sprint-summary: explain the sprint to the whole team

Sprint: $ARGUMENTS

Jira: site `auris-traffic-sim.atlassian.net`, cloudId
`57ca0dc6-0aa3-41de-80ed-0f919fc5be8a`, project `SCRUM`. Sprint names look
like `S1 - Ortam ve Temel`.

**Reader:** a teammate who did not work on most of these tasks and wants to
understand the whole project after this sprint. Write in Turkish, in plain
words. Explain every technical term the first time. Say *why* a file exists,
not only what it contains. File paths, commands and code stay as they are.

Output stays in the repo: `docs/sprints/sprint-<N>.md` and the shared glossary
`docs/glossary.md`. Do not publish anywhere else. Do not commit.

## Step 1: Find the sprint and its tasks

1. Resolve the sprint. Empty input: `sprint in openSprints()`. A number N:
   the sprint whose name starts with `S<N> `. If it is ambiguous, ask.
2. `searchJiraIssuesUsingJql` with `project = SCRUM AND sprint = "<name>"
   ORDER BY key`, `view: "evidence"`. Note the sprint goal, start and end dates.
3. Group the tasks by status: done, in review, still open. All of them go in
   the document; unfinished ones are marked as such.

## Step 2: Read every task

Start `auris-task-reader` agents in parallel, two or three keys each, asking
for their standard report. Then also collect from the repo directly:

- commits in the sprint window that carry no task key
  (`git log --since=<start> --until=<end> --format="%h %s"`), so nothing is
  lost from the file map,
- decision-log rows in `.claude/skills/auris-notes/notes/**` dated inside the
  sprint,
- the previous sprint document `docs/sprints/sprint-<N-1>.md`, if it exists,
  so you describe only what changed and link back for the rest.

## Step 3: Run the tests

1. `docker compose run --rm auris-tests -v` (rebuild `auris-backend` first if
   `backend/requirements/` changed in the sprint) and record the exact result
   and date.
2. Read every test file under `backend/tests/` that was added or changed in the
   sprint and note what each test checks and what data it uses.
3. List the backend modules under `backend/auris/` that have no tests yet.
4. If tests fail, write that in the document as it is. Do not fix code here.

## Step 4: Write the document

Write `docs/sprints/sprint-<N>.md` with these sections, in this order:

1. **Sprint özeti:** goal (from Jira), what was reached and what was not,
   table of tasks: key, title, owner, status, one-line result.
2. **Büyük resim:** the parts of the system (frontend, backend, worker,
   broker, data folder) and how data flows between them, as a Mermaid diagram
   followed by a short explanation. Mark what this sprint added or changed.
   Base the parts on `docker-compose.yml` and the HLD in `docs/reports/`.
3. **Task'lar tek tek:** for each task: what it was for, what was built, the
   main decisions and why, what later tasks must know. Link the handoff note.
4. **Dosya haritası:** one table per area (backend, config, data, deploy,
   frontend, docs, scripts): Dosya | Ne işe yarar | Neden yazıldı | Task.
   Include every file added or meaningfully changed in the sprint. Group large
   generated data files on one row and say how they are produced.
5. **Testler:**
   - *Nasıl çalıştırılır:* the `auris-tests` commands (all, unit only,
     integration only, one folder, ruff) and when to rebuild the image.
   - *Otomatik testler:* Test dosyası | Neyi doğrular | Kullandığı veri |
     Unit/Integration, followed by the result from Step 3.
   - *Kabul kontrolleri:* for each task, how its `Bitti sayılır` items were
     checked (from the "Nasıl doğrulanır" part of the handoff note).
   - *Henüz test edilmeyenler:* modules and behaviour with no test.
6. **Kararlar:** the decisions in force after this sprint (auris-notes rows and
   handoff notes), each with its reason and task.
7. **Sözlük:** the terms that first appeared in this sprint, each linked to
   `docs/glossary.md`.
8. **Açık konular ve riskler:** open decisions, known gaps, risks, and what
   the next sprint depends on.
9. **Kendini test et (optional):** ask the user whether to add 5-10 short
   questions with answers in a collapsed `<details>` block.

Mark anything you could not confirm with "(doğrulanamadı)" instead of guessing.

## Step 5: Update the glossary

`docs/glossary.md` is one shared glossary that grows each sprint. If it does
not exist, create it and seed it from the terms in `docs/reports/` (HLD,
analysis, specification: for example TH, MK1-MK6, R1-R18, S1-S5, AS1-AS6).
Add only new terms. Each entry: **term**, one or two sentences, where it is
used in the project (file or component), the sprint it first appeared in.
Keep the entries in alphabetical order. Never delete an entry; if a meaning
changed, update it and note the sprint.

## Step 6: Hand over

Show the user a short outline of what you wrote (section headings, counts of
tasks, files and tests, open issues) and the file paths. Ask them to read it
and say what to change. Suggest a commit message
`docs: sprint <N> summary` and the files to stage. Do not commit.
