# Human roles and rotation

The project asks for four human roles. In a team of two, each person covers two roles and the
roles rotate between Change Requests.

| Role | Gate | Decides |
|---|---|---|
| `product_owner` | requirements | clarifies an ambiguous Change Request (`02-human-requirement-decision.json`) |
| `tech_lead` | plan | approves, modifies or rejects the plan; amends it when a run is stuck |
| `reviewer` | review | decides every finding (ACCEPTED / REJECTED / MODIFIED / DEFERRED), raises findings the agents missed |
| `release_manager` | release | READY FOR HUMAN MERGE or NOT READY, from the consolidated evidence |

## What happened in the first four runs

CR-001, CR-002, CR-003 and CR-005 were run by one person (Rafael Leonardo Madera López), so every
human decision in `runs/` carries that name in all four roles. The factory enforces the role of
each decision (a wrong role is refused) but cannot tell whether one person plays them all. The
rotation below starts with the next runs.

## Rotation from now on

| Run | `product_owner` | `tech_lead` | `reviewer` | `release_manager` |
|---|---|---|---|---|
| Rehearsal of a new Change Request | Carlos Israel Ruz Ruz | Rafael Leonardo Madera López | Carlos Israel Ruz Ruz | Rafael Leonardo Madera López |
| Defense (surprise Change Request) | Rafael Leonardo Madera López | Carlos Israel Ruz Ruz | Rafael Leonardo Madera López | Carlos Israel Ruz Ruz |

This is a proposal for the two people to confirm. Whoever holds a role types their own name in
`--by`; the evidence of the run then shows who decided what.

## Rule for pull requests

The factory never merges. A pull request that changes the factory or adds a run is merged by
the person who did not write it, after reading it. Until now most pull requests were merged by
their author.
