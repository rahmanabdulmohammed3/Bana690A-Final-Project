# Individual contribution statements

One paragraph per person, read next to `git log --author="<name>"`. **Status: draft, Dec 1.** Each person must rewrite their own paragraph in their own words before Dec 11. A statement must claim only what the history and the artifacts show.

**State of the history on Dec 1** (`git log --format='%an' | sort | uniq -c`):
- Abdul Rahman Mohammed: 1 commit (the initial commit from the template).
- Claude (AI assistant): 13 commits as of this draft, including the one that adds it. Re-run the command before submission.
- Sharon Das, Myong Pak: no commits yet.

Every member should commit their own work under their own name before submission. The individual grade reads this history.

## Abdul Rahman Mohammed, rahmanabdulmohammed3

**What I built.**
- I created the team repository from the course template (commit `1b3f515`).
- I wrote the proposal deck (*BANA 690A Proposal Governed Analytics Agent Team (Hospitals)*).
- I directed the AI-assisted build recorded in pull request #1. The code and document commits there are authored by Claude, not by me (see the AI assistant section below).

*[Add anything you built yourself, by file name, once it is committed under your name.]*

**What I decided.** I chose to adopt charter v1.1 after the backdoor test showed the template charter shipping a backdoored model: trimmed mean, secure aggregation off, member floor 0.65 (`governance/federation_policy.json` `change_log`). I accepted that the coordinator would then see each hospital's update, because the alternative was a compromise nobody could detect. I also asked for our own recommendation rule in place of the template's (team rule v1, agent policy v1.3), and for the CI gate to be shown failing and passing on GitHub.

**What I learned.** *[In your own words. Candidates from the evidence:*
- *a gate can pass a model that is unsafe (E9);*
- *a privacy control and a robustness control can be mutually exclusive (secure aggregation against trimmed mean);*
- *the hospital whose patients the agents act on is the one federation helps least.]*

**What I would do differently.** *[In your own words. For example: commit my own work under my name from the start, and put a calibration check in the charter's gate.]*

## Sharon Das, *[GitHub username]*

*[The proposal names you as owner of the descriptive, diagnostic, predictive and prescriptive specialists. The history shows no commits from you yet. Before Dec 11, commit your work under your own name and describe it here:]*

**What I built (files and tools by name):**
**What I decided (a charter or policy line I argued for, and why):**
**What I learned:**
**What I would do differently:**

## Myong Pak, *[GitHub username]*

*[The proposal's roles slide had a placeholder for the governance and CI owner. If that is you, the agent policy's `approved_by` field still needs your name. The history shows no commits from you yet. Before Dec 11, commit your work under your own name and describe it here:]*

**What I built (files and tools by name):**
**What I decided (a charter or policy line I argued for, and why):**
**What I learned:**
**What I would do differently:**

## AI assistant (disclosure, not a team member)

Claude Code (Anthropic) authored the commits marked `Claude` in `git log`, at the team's direction:
- **Experiments:** the federation experiments E1 to E10 (`experiments/run_experiments.py`), the checkpoint and demo scripts.
- **Engine fix:** robust aggregation with DP in `fl/federation.py`.
- **Agent code:**
  - the five added tools;
  - team rule v1;
  - the approval screen;
  - the small-cell rule;
  - the coordinator's routing changes;
  - the synthetic discharge notes and their generator;
  - the tests and the gold set;
  - the policy and charter edits.
- **Drafts:** the governance documents, this file and the final report.

These commits are not any team member's individual contribution. Every team member must still be able to explain every artifact in the demo and the questions after it.
