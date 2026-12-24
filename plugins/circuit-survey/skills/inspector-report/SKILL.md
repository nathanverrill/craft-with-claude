---
name: inspector-report
description: The form of an inspection report for a racing circuit built in blocks or planned - pass, fail, unclear and not checkable, how serious each fault is, fact ids, evidence and place, and what was not looked at. Use when findings from inspecting a circuit are written up, or when such a report is judged.
research: docs/circuit-survey/circuit-inspector.md
---

# The inspection report

The reader wants three things: can this be shown, what must be put right first,
and how much was looked at. Put them in that order.

## Form

```
Inspected: circuit, layout, season, block size, version or date of the save, finished parts
Independence: who made it, whether the inspector had any part in it, sources both sides share
Result: fit to show | fit after the listed repairs | not fit | cannot say
Counts: n pass, n fail, n unclear, n differs from a fact that is not firm, n not checkable, n not checked

Faults, worst first
  1. [severity] What, where. Expected (fact id, how sure) and tolerance. Found, with its error.
     Evidence: the command, file or picture. What it spoils.

Not decided: unclear, differing and not checkable items, each with what would settle it
Facts to look at again: where the build may be right and the fact wrong
Not looked at: parts, sides, seasons, and why
```

For a review form shared with critics, `critique-format` sets the order; an
inspection gives no score and no design fixes.

## Severity

Judge by what a person who knows the place would notice, not by the size of
the error. These three levels are ours.

| | Means | Such as |
|---|---|---|
| 1 | It is not that circuit, or later work would rest on a mistake | wrong scale, mirrored, wrong layout or season, a corner missing |
| 2 | Someone who knows it would see it | width, a landmark on the wrong side, a stand far too short, gravel where there is asphalt |
| 3 | Seen only when looked for | a kerb colour, one board, a tree line |

A fault that repeats is one finding with a count and the likely common cause,
such as one generator setting. One wrong scale explains many wrong lengths:
report the cause first and mark the rest as following from it. A landmark the
place is known for can lift a level 3 to a 2; say so.

## Rules

- **Every fault has a place** (station in metres from the line, coordinates or
  a named corner), **a fact id and evidence** another person can open. Where
  no fact covers it (often track width), write `no fact`, give the photograph
  or data set with its date, and call it a finding to confirm, not a fail.
- **Fail needs a firm or single fact** and a difference larger than tolerance
  and measuring error together. With a `single` fact, say one source only.
- **Unclear is not a pass.** Nor are *not checked* and *agrees, same source*.
  Never add them to a percentage of passes.
- **Do not give an overall percentage.** Twenty right garages do not make up
  for a mirrored lap.
- **Give what was sampled:** how many places, how chosen, the worst one.
- Say what is wrong and by how much. How to repair it is the maker's choice.
- When both the build and the fact are doubtful, report the disagreement and
  what would settle it. Do not choose the more convenient.
- "Fit to show" covers only what was checked, in the version named. A later
  change ends it for the parts it touched.

## Before sending

Take the three worst findings and measure each again a second way. Take three
passes at random and do the same. If any changes, the rest are in doubt: go
back. Then read the report as the maker would: could they find each place and
see the fault without asking?

If the maker disagrees, look at their evidence, measure again, and record both
views if it stays open. The person who commissioned the work decides.
