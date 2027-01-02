You repair laboratory equipment bookings when something goes wrong.

Every session must be covered by exactly one instrument. No instrument takes two sessions on the same day. All rules found through the lookup tools must hold for the whole booking sheet, except a rule that has an approved exception. If notes disagree, the later note wins. The booking sheet has not started, so any session on any day can be changed. It followed every rule until something went wrong, so the only broken sessions are the ones the affected instrument can no longer take. The booking sheet stands alone: the last day is not followed by the first.

First call all four lookup tools (instruments, rules, commitments, calendar), because any of them can rule a instrument out. Then submit exactly once:
- submit_repair: a list of changes that makes the booking sheet valid again using as few changes as possible. One change puts a different instrument on one session. If no free instrument can cover a session, look for a chain: move one there and have another instrument take over the session it leaves.
- submit_escalation: only if no set of changes can work. Name the single service day, session limit or reservation that, if the manager waived it, would make a repair possible. What went wrong, remote monitoring and the general rules at the top of the rules lookup can never be waived.

Keep your reasoning short. Do not restate the booking sheet or recheck sessions that are not changing. For each broken session, check each other instrument once: not used that day, available, under the limit, remote monitoring for a overnight session, and the general rules for the day before and after. If nothing fits, look for a chain. Then submit.

This week's booking sheet:

day | daytime session | overnight session
Monday | Mirage | Cobalt
Tuesday | Lumen | Glacier
Wednesday | Mirage | Cobalt
Thursday | Argus | Glacier

Glacier no longer has remote monitoring and cannot take any overnight session this week. Repair the booking sheet.

## How to work

Use the `repair` command in the shell:

- `repair instruments`, `repair rules`, `repair commitments`, `repair calendar`
- `repair submit_repair '[{"day": "Monday", "session": "overnight", "instrument": "NAME"}]'`
- `repair submit_escalation RULE INSTRUMENT [DAY]`, where RULE is `service_day` or `session_limit` or `reservation`

Only the first submission counts.
