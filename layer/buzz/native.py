#!/usr/bin/env python3
"""One-request local UI bridge to the public thou store, not a model tool.

    python3 layer/buzz/native.py OPERATION < request.json

By default (when root is omitted), every request resolves the thou S1.1 store
location: $ME_HOME if set and non-empty, else ~/.me. Passing an explicit
absolute root acts as an off-spec local override. There is no migration,
network call, or durable host cache. Mutations require approved: true from the
trusted local UI. That flag is an affirmation, NOT authentication: the caller
must keep this process off the model-tool surface.

status/context return root, memory, revision and notices. context also returns a
context_token and person/watch entries. pending returns the layer's proposals and
invalid lists with the same status fields. Mutations return the layer's receipts.
policy takes state; decide takes proposal, decision, words and target; start takes
text. Errors have {ok: false, error: {code, message}}; the CLI exits 1 on error.

Following S2.2, hidden entries (starting with ".") and unknown top-level entries
are ignored without reading them or rejecting the store; non-hidden unknown
top-level entries are reported in notices while memory is not off. An off read
inspects policy alone. No automatic conversion exists.

Context preserves original UTF-8 text, including CRLF and list markers. If the
layer would remove a BOM or hidden characters, context fails closed rather than
silently changing the person's words. Tokens bind root, policy and the relevant
bytes, not just timestamps. They are comparison tokens, not authorization tokens.
Read snapshots detect ordinary concurrent edits without writing a read lock; as
with the public layer, they are not a transaction against uncooperative editors.
"""

import hashlib
import json
import os
from pathlib import Path
import sys

# Running this adapter must not leave host/layer bytecode files behind.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from thou_host import formats
from thou_host.host import Host, HostError
from thou_host.storefs import Missing, StoreFS, location

MAX_INPUT_BYTES = 64 * 1024
OPERATIONS = {
    "status": {"root"},
    "context": {"root"},
    "pending": {"root"},
    "decide": {"root", "approved", "proposal", "decision", "words", "target"},
    "start": {"root", "approved", "text"},
    "policy": {"root", "approved", "state"},
}
KNOWN_TOP_LEVEL = frozenset({
    "me.md", "watches.md", "topics", "projects", "proposals",
    "journal.md", "policy.json", "forgotten.json", "rules.md",
})
SOURCES = ("me.md", "watches.md")


def _fail(code, message):
    raise HostError(code, message)


def _digest(*parts):
    digest = hashlib.sha256()
    for part in parts:
        data = part if isinstance(part, bytes) else json.dumps(
            part, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return digest.hexdigest()


def _root(value):
    if (not isinstance(value, str) or not value or not os.path.isabs(value)
            or ".." in value.split("/") or "\\" in value
            or any(ch in value for ch in "\r\n\t") or formats.hidden(value)):
        _fail("bad_root", "root must be an explicit absolute store directory without traversal or control characters.")
    root = os.path.normpath(value)
    if os.path.lexists(root) and not os.path.isdir(root):
        _fail("bad_root", "root is not a directory.")
    return root


def _resolve_root(request):
    if "root" not in request:
        return _root(location())
    return _root(request.get("root"))


def _ignored_top_level(root):
    """S2.2: ignore hidden and unknown top-level entries without reading them."""
    try:
        entries = sorted(os.listdir(root))
    except OSError:
        return []
    return [name for name in entries if not name.startswith(".") and name not in KNOWN_TOP_LEVEL]


class _ObservedFS(StoreFS):
    """Observe existing StoreFS reads for fingerprints; do not change file access."""

    def __init__(self, root):
        super().__init__(root)
        self.policy_seen = ("missing", None)
        self.source_hashes = {}

    def kind(self, rel):
        kind = super().kind(rel)
        if rel == "policy.json":
            self.policy_seen = (kind, None)
        return kind

    def read(self, rel):
        try:
            data = super().read(rel)
        except Missing:
            if rel == "policy.json":
                self.policy_seen = ("unreadable", None)
            raise
        if rel == "policy.json":
            self.policy_seen = ("file", data)
        elif rel in SOURCES:
            self.source_hashes[rel] = _digest(data)
        return data


class BuzzHost(Host):
    """Public Host semantics and locks, with adapter identity and UI preconditions."""

    def __init__(self, root, operation):
        super().__init__(root=root)
        self.fs = _ObservedFS(root)
        self.operation = operation
        self.policy_choice = None
        self.checks = []
        self._displayed = None

    def who(self, agent=None):
        return "buzz-thou 0.1.0 (native-ui)"

    def host(self):
        info = super().host()
        return dict(info, name="buzz-thou", version="0.1.0")

    def state(self):
        state = super().state()
        self.checks.append((state["memory"], self.fs.policy_seen))
        return state

    def _decode(self, rel, data, notices):
        text = super()._decode(rel, data, notices)
        if text.encode("utf-8") != data:
            _fail("hidden_characters", "Context contains a BOM or hidden characters. Review the source file; the bridge will not silently rewrite its words.")
        return text

    def _lock(self, agent):
        token = super()._lock(agent)
        try:
            # Recheck after waiting for another conforming writer. The underlying
            # Host still owns the mutation, atomic replacement and journal.
            if self.operation == "policy":
                if self.policy_choice == "on" and self.fs.kind("policy.json") == "file":
                    _, _, obj = formats.parse_policy(self.fs.read("policy.json"))
                    if not formats.spec_supported(obj):
                        _fail("unsupported_spec", self._spec_message(obj))
            else:
                state = self.state()
                if state["memory"] == "off":
                    _fail("memory_off", "Memory is off; nothing was changed.")
                if not formats.spec_supported(state["obj"]):
                    _fail("unsupported_spec", self._spec_message(state["obj"]))
                if self.operation == "decide" and state["memory"] == "absent":
                    _fail("absent", "There is no public store to decide a proposal in.")
        except BaseException:
            self.fs.unlock(token)
            raise
        return token

    def decide(self, proposal, decision, *, words, target):
        # Required keyword arguments prevent the layer's optional-comparison path.
        self._displayed = (words, target)
        try:
            return super().decide(proposal, decision, words=words, target=target)
        finally:
            self._displayed = None

    def _read_pending(self, rel):
        data, proposal = super()._read_pending(rel)
        # This runs INSIDE Host.decide's lock and on every retry. The layer's own
        # comparison allows display-equivalent whitespace; this UI requires exact
        # bytes-as-text from the proposal the person reviewed, for refusal too.
        if self._displayed is None:
            _fail("bad_request", "A decision requires the displayed words and target.")
        words, target = self._displayed
        if words != proposal.body:
            _fail("words_differ", "The proposal's words changed. Reload and review it before deciding.")
        if target != proposal.fields["target"]:
            _fail("target_differs", "The proposal's target changed. Reload and review it before deciding.")
        return data, proposal


def _metadata(host, path):
    kind = host.fs.kind(path)
    if kind != "file":
        return [path, kind]
    try:
        info = os.lstat(host.fs.abs(path))
    except FileNotFoundError:
        _fail("context_changed", "The store changed during the read. Try again.")
    return [path, kind, info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns]


def _snapshot(host):
    state = host.state()  # Policy first. Missing policy still means on on public main.
    policy = host.fs.policy_seen
    metadata = []
    notices = list(state["notices"])
    if state["memory"] != "off":
        unknown = _ignored_top_level(host.root)
        if unknown:
            notices.append("ignored: " + ", ".join(formats.shown_name(name) for name in unknown) + " (S2.2)")
        if state["memory"] == "on":
            metadata = [_metadata(host, path) for path in SOURCES]
            # Status also invalidates a UI's proposal list on external decisions
            # or new proposals, without reading any proposal bodies here.
            names, prop_notices = host.fs.listdir("proposals")
            metadata.append(["proposals/notices", prop_notices])
            for name in names:
                if not name.endswith(".md") or not formats.is_utf8(name):
                    continue
                path = "proposals/" + name
                try:
                    host.fs.check(path)
                except ValueError:
                    continue
                metadata.append(_metadata(host, path))
    result = {"root": host.root, "memory": state["memory"],
              "revision": _digest("buzz-revision-v1", host.root, state["memory"], *policy, metadata),
              "notices": notices}
    return result, policy


def _notices(result, *answers):
    for answer in answers:
        for notice in answer.get("notices", []):
            if notice not in result["notices"]:
                result["notices"].append(notice)


def _watch_items(text):
    """S4.1: original top-level list items, including their indented continuations."""
    item, fence = [], None
    for line in formats.split_lines(text):
        if fence:
            if line.startswith(fence):
                fence = None
            continue
        if line.startswith(("```", "~~~")):
            if item:
                yield "".join(item)
                item = []
            fence = line[:3]
        elif line.startswith(("- ", "* ")):
            if item:
                yield "".join(item)
            item = [line]
        elif item and line.startswith((" ", "\t")):
            item.append(line)
        else:
            if item:
                yield "".join(item)
                item = []
    if item:
        yield "".join(item)


def _stable(host, before, after):
    if (before["revision"] != after["revision"]
            or any(check != host.checks[0] for check in host.checks)):
        _fail("context_changed", "The store changed during the read. Reload before sharing or deciding.")


def _read(host, operation):
    before, policy = _snapshot(host)
    if operation == "status":
        return before
    if before["memory"] != "on":
        if operation == "pending":
            return dict(before, proposals=[], invalid=[])
        return dict(before, entries=[], context_token=_digest(
            "buzz-context-v1", host.root, before["memory"], *policy, []))
    if operation == "pending":
        answer = host.pending()
        after, _ = _snapshot(host)
        if after["memory"] != "on":
            return dict(after, proposals=[], invalid=[])
        _stable(host, before, after)
        _notices(after, answer)
        return dict(after, proposals=answer["proposals"], invalid=answer["invalid"])

    person = host.mount()
    watches = host.recall(["watches.md"], purpose="briefing")
    after, policy = _snapshot(host)
    if after["memory"] != "on":
        return dict(after, entries=[], context_token=_digest(
            "buzz-context-v1", host.root, after["memory"], *policy, []))
    _stable(host, before, after)
    _notices(after, person, watches)
    for skipped in watches.get("skipped", []):
        if skipped["reason"] != "it does not exist":
            after["notices"].append("watches.md was not recalled: " + skipped["reason"] + ".")
    entries = [{"id": "person:me.md", "path": "me.md", "kind": "person", "text": file["text"]}
               for file in person["files"]]
    occurrences = {}
    for file in watches["files"]:
        for text in _watch_items(file["text"]):
            if not text[2:].strip():
                continue
            key = _digest(text)
            occurrences[key] = occurrences.get(key, 0) + 1
            entries.append({"id": "watch:" + key + ":" + str(occurrences[key]),
                            "path": "watches.md", "kind": "watch", "text": text})
    token = _digest("buzz-context-v1", host.root, after["memory"], *policy,
                    [(path, host.fs.source_hashes.get(path)) for path in SOURCES])
    return dict(after, entries=entries, context_token=token)


def _dispatch(operation, request):
    if not isinstance(operation, str) or operation not in OPERATIONS:
        _fail("bad_operation", "Operation must be status, context, pending, decide, start or policy.")
    if not isinstance(request, dict):
        _fail("bad_request", "The request must be one JSON object.")
    if set(request) - OPERATIONS[operation]:
        _fail("bad_request", "The request has fields this operation does not accept.")
    root = _resolve_root(request)
    mutation = operation in ("decide", "start", "policy")
    if mutation and request.get("approved") is not True:
        _fail("approval_required", "This operation requires approved: true from the local UI.")
    if operation == "decide":
        if (not isinstance(request.get("proposal"), str)
                or not formats.ID_RE.fullmatch(request["proposal"])):
            _fail("bad_request", "proposal must be a public thou proposal ID, not a path.")
        if request.get("decision") not in ("accept", "refuse"):
            _fail("bad_request", "decision must be accept or refuse.")
        if not isinstance(request.get("words"), str):
            _fail("bad_request", "words must contain the exact displayed proposal body.")
        if (not isinstance(request.get("target"), str)
                or not formats.TARGET_RE.fullmatch(request["target"])):
            _fail("bad_request", "target must be the exact displayed public proposal target.")
    if operation == "start" and not isinstance(request.get("text"), str):
        _fail("bad_request", "start requires the person's text.")
    if operation == "policy" and request.get("state") not in ("on", "off"):
        _fail("bad_request", "state must be on or off.")
    host = BuzzHost(root, operation)
    try:
        if not mutation:
            return _read(host, operation)
        if operation == "decide":
            result = host.decide(request["proposal"], request["decision"],
                                 words=request["words"], target=request["target"])
        elif operation == "start":
            result = host.start(request["text"])
        else:
            host.policy_choice = request["state"]
            result = host.policy(request["state"])
        return dict(result, root=root)
    finally:
        host.session.clear()
        host.fs.source_hashes.clear()
        host.fs.policy_seen = ("missing", None)
        host.checks.clear()


def handle(operation, request):
    """In-process protocol entry for the trusted UI and tests; no output or cache."""
    try:
        return {"ok": True, "data": _dispatch(operation, request)}
    except HostError as exc:
        return {"ok": False, "error": {"code": exc.code, "message": exc.message}}
    except (OSError, Missing):
        return {"ok": False, "error": {"code": "io_error", "message": "The store could not be accessed. A failed write may be partial; inspect its journal before retrying."}}
    except Exception:
        return {"ok": False, "error": {"code": "internal_error", "message": "The bridge could not complete the request. Inspect the store before retrying a write."}}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate member")
        result[key] = value
    return result


def _constant(value):
    raise ValueError("non-JSON constant")


def main(argv=None, stdin=None, stdout=None):
    argv = sys.argv[1:] if argv is None else argv
    stdin = sys.stdin.buffer if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    try:
        if len(argv) != 1 or argv[0] not in OPERATIONS:
            _fail("bad_operation", "Supply exactly one supported operation.")
        raw = stdin.read(MAX_INPUT_BYTES + 1)
        if len(raw) > MAX_INPUT_BYTES:
            _fail("input_too_large", "The JSON request exceeds the 64 KiB limit.")
        try:
            request = json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_constant)
        except (ValueError, UnicodeError, RecursionError):
            _fail("bad_json", "Input must be one valid UTF-8 JSON object with no duplicate members.")
        result = handle(argv[0], request)
    except HostError as exc:
        result = {"ok": False, "error": {"code": exc.code, "message": exc.message}}
    except OSError:
        result = {"ok": False, "error": {"code": "io_error", "message": "The request could not be read."}}
    stdout.write(json.dumps(result, ensure_ascii=True) + "\n")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
