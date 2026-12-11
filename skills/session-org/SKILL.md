---
name: session-org
description: Run a project as an organisation of Claude sessions - one leader session that takes the user's instructions and hands each one to the worker session that owns that area (one per design stage or feature area), with workers sending their full report back to the leader and only saying a one-word "done" in their own session. Use when the user asks to split work into nested or linked sessions per stage, to make this session the leader of its sessions, to route an instruction to "the session for X", or to set up a reporting chain between sessions. Needs the desktop app's session tools.
---

# session-org

A leader session talks to the user. Worker sessions do the work, one per area. Instructions go down, full reports come back up. The leader never does a worker's job itself.

## 1. Build the organisation

1. **List the areas.** Take them from the project's design document (its stages or sections), or ask in one sentence. Aim for 5 to 12 areas. A one-off task is not an area.
2. **Reuse before creating.** `list_sessions {"linked": true, "include_archived": true}` shows the existing sessions. If one already covers an area:
   - rename it with `set_session_title`;
   - if it is archived, bring it back with `unarchive_session`.
3. **Create the missing workers in one message.** Call `start_session` once per area, with these settings:
   - `initiation: "user_asked"`, `context: "fresh"`;
   - `use_worktree: false` when they share one plain folder.

   Each brief:
   - names the area and the relevant design sections;
   - repeats the project's build and test rules;
   - names the processes and folders the worker must never touch.

   Its first task is only to map the area: the files and functions that implement it, and the items still waiting for the user's confirmation. It changes no code yet, then waits.
4. **Name them alike.** Every worker title ends with the same team word, without stage numbers, for example "Timeline team". A helper that applies a tool to the project, rather than building part of it, gets a different word.
5. **Write the reporting rule.** Run the script with the leader's own session id:

   `python3 ~/.claude/skills/session-org/scripts/org.py rules <project>/CLAUDE.md --leader <leader-id> --done "<done word in the user's language>"`

   New sessions read `CLAUDE.md` when they start; running sessions do not. So also send each running worker the rule once, and tell it to reply only with the done word.
6. **Remember the routing.** Save a memory with the area → session id table, the leader id and the reporting rule. Without it, a later conversation sends work to the wrong place.

## 2. Hand down an instruction

- Match the request to one area, and `SendMessage` (`to`: the worker's id) with a full brief:
  - the user's words, quoted exactly;
  - what to change and where;
  - what must keep working;
  - the tests to run;
  - the limits;
  - the reminder to send the full report to the leader and then say only the done word.
- A request that fits no area gets a new worker only if it will recur. Otherwise give it to the closest worker.
- Tell the user in one or two lines which worker took it and what you asked for.

## 3. Relay the reports

- The full report arrives as a cross-session message from the worker. Relay it to the user completely, in plain words: what changed, what was tested, what was not checked.
- The turn-end note that only says the done word needs one line at most.
- When the user confirms a result, mark that item confirmed in the design document. That is a one-line edit the leader does itself.

## Known limits

- A session nests in the sidebar under the session that started it, and an existing session cannot be moved under another. To nest a worker under a sub-leader, the user must ask the sub-leader directly.
- When a worker tries to start a session because another session asked it to, auto mode blocks it ("Unsanctioned Communication"). Workers report back instead; only the user or the leader starts sessions.
- A worker may refuse a peer's instruction. If it does, tell the user to message that worker directly.
- Never pass permissions down. A worker must not do anything the user denied the leader.
