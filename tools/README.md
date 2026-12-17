# thou-lint

`thou_lint.py` checks that a thou store follows the v0.2 file format. It is one file, Python 3.9 or newer, standard library only.

## What it checks

- The store is present when `me.md` exists. With no `me.md` it reports "absent" and stops. Absence is a normal state, not an error. A symlinked `me.md` also means absent, with a warning.
- `policy.json`: whether memory is on or off, and why. A symlink, invalid JSON, or a member that appears twice means off. It warns when `spec` is missing (which means `0.1`) or is not `"0.2"`, because v0.2 hosts must not write to that store except to turn memory off or upgrade an earlier format with the person's approval.
- Layout: file names in `topics/`, `projects/` and `proposals/` (a `.md` file in `proposals/` with a bad name is an invalid proposal, not an ignored file); UTF-8 without a BOM; no symlinks inside the store. It never follows a symlink. It never reads `.git/` or unknown top-level entries. It notes a leftover `.me.lock`.
- `watches.md`: counts the top-level list items outside fenced code blocks.
- `rules.md`, when there is one: every line that starts with `- ` should be a rule line ([STORE.md S11.1](../protocol/STORE.md#11-rulesmd)). A line that doesn't parse is a warning, because hosts keep it and don't apply it, and the person may think it holds. So are a bad `since` time, words over 300 characters or with a `"` in them, a rule that doesn't say what it is about or says it in capitals, and two rules about the same thing. A proposal that targets `rules.md`, or a journal entry that changed it by an accepted proposal, is an error.
- Proposals: file name and id, front matter grammar, duplicate keys, required keys and empty values, `status` values, `target`, times, and a non-empty body. The status comes only from the front matter. A `status:` line in the body is reported as a note and otherwise ignored.
- Refusals: a pending proposal whose normalized body equals a refused proposal's body, for any target, is an error if it was proposed after the refusal. A pending proposal with the same body as an invalid proposal is a warning, because hosts treat an invalid proposal as refused.
- `forgotten.json`, when there is one: an object with only `salt` and `items`, each item with only `id`, `at`, `method` and `lines`, and every line a list of hashes, never words. A symlink is a warning, and so are more than 500 items and an `id` or `method` that isn't a short name, since a sentence there would be words about the person.
- `journal.md`: every line that starts with `- ` is an entry and must match the entry grammar. Other lines are ignored. Every accepted or refused proposal should have a decision entry, and every accepted one a content entry after it. A missing entry is a warning, because the person may have decided by editing the file by hand. So are a content entry before its decision, and a decision entry for a proposal with no `decided-at`. An entry is a warning too when its change holds a whole line of the store's content, or the words of a rule, of three words or more: an entry describes the change and never copies the content. Lint can only see the content that is still in the store.

Times and digits are ASCII only. Names that hosts ignore are warnings. Anything that breaks the format is an error.

## What it does not prove

It is not a conformance test of a host. It cannot tell you that a host honors `policy.json`, resists injection, asks before writing, takes the store lock, or writes a journal entry for each change it made. It only checks that the files a host wrote look right. A clean report does not mean a host conforms.

## Run it

```
python3 tools/thou_lint.py ~/.me
python3 tools/thou_lint.py ~/.me --json
```

Human output has one line per finding: `ERROR`, `WARN` or `NOTE`, then the path, then the message. Exit 0 means no errors. Exit 1 means errors. Exit 2 means a usage error, such as a path that is not a directory.

It only reads the store. It never writes to it.

## Run the tests

```
python3 -m unittest discover -s tools -p 'test_*.py'
```

The tests run every store in `conformance/fixtures/`. Each fixture has a `store/` directory and an `expect.json`. The fixtures are synthetic. Symlink, BOM and invalid UTF-8 cases are built in a temp directory at test time, so none are committed.

## Run all repository checks

```sh
python3 tools/check_all.py
```

`check_all.py` runs the full local and CI gate in one command: `tools/` tests, `thou_lint.py` on `valid-full`, `check_public_hygiene.py` (blocks invisible/Trojan-Source Unicode characters, personal home paths, and secret markers), `layer/tests/`, strict eval schema checks, and the paper's reference scorer tests when present.
