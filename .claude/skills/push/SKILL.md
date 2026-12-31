---
name: push
description: Commit the user's changes and push them to GitHub under the user's name only, with no Claude co-author or attribution. Only when the user types /push.
disable-model-invocation: true
argument-hint: "[what the changes are about]"
---

# Commit and push to GitHub

About: $ARGUMENTS

This is the only time Claude may commit or push (`working-style.md`). Ask before each step that
changes git: the commit and the push.

## 1. Look at the changes
- Run `git status --short` and `git diff --stat`. Show the user a short list of the changed and
  new files, in plain words (what each change is).
- **Never commit these:** `.env`, `venv/`, `data/vectorstore/`, `__pycache__/`,
  `.claude/settings.local.json`, temporary or scratch files. Stop and ask if one is not ignored.
- Warn about files over 50 MB (GitHub refuses files over 100 MB).
- Never touch `data/scraped/raw_pages.json` except to commit it unchanged if it is new.

## 2. Check for secrets
Before committing, search the files to be committed for keys:
```
git diff --cached -U0 | grep -nE "gsk_[A-Za-z0-9]{10,}|lsv2_[a-z]{2}_[A-Za-z0-9]{10,}|API_KEY=[^ ]+"
```
(run it after `git add`, before `git commit`). If anything is found: **stop**, unstage it with
`git restore --staged <file>`, and tell the user. Never print the key itself.

## 3. Check the author
`git config user.name` and `git config user.email` must be the user's own (Alaa-Affori).
If not, stop and ask.

## 4. Write the commit message
- Same style as the earlier commits: a short title in the imperative ("Add ...", "Improve ..."),
  then a blank line and a few "- " bullet points.
- **No attribution:** no `Co-Authored-By` line, no "Claude", no "Generated with ..." text.
- Show the message to the user and wait for their OK or changes.

## 5. Branch
Ask the user: push to `main` (as in the earlier commits) or to a new branch? Follow their answer.

## 6. Commit and push
- `git add` only the files agreed in step 1 (name them; do not use `git add -A`).
- Run the secret check from step 2.
- `git commit -m "<title>" -m "<bullets>"`
- Check the result: `git log -1 --format="%an <%ae>%n%B"`. The author must be the user, and the
  message must not contain "Claude" or "Co-Authored-By". If it does, fix it with
  `git commit --amend` **before** pushing.
- `git push origin <branch>` (and `-u` for a new branch).
- **Never** use `--force`, `--no-verify`, or amend a commit that is already pushed.

## 7. Report
The commit id, the branch, the link
`https://github.com/Alaa-Affori/lexag-human-rights-chatbot/commit/<id>`, and the list of files.
