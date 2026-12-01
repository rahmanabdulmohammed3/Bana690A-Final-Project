#!/usr/bin/env bash
# The three Dec 7 demo questions with the scripted planner, traces saved to artifacts/demo/.
#   bash experiments/demo_runs.sh
# The approval in q2 is answered "y" from stdin so the trace is reproducible; in the live demo a person answers it.
# With a key, add the LLM runs:  PLANNER=openai bash experiments/demo_runs.sh   (writes q*_openai.txt)
set -euo pipefail
cd "$(dirname "$0")/.."
P=${PLANNER:-scripted}
mkdir -p artifacts/demo
[ -f models/federated_model.json ] || python run_federation.py > /dev/null
Q1="Harbor's elderly patients who live alone look safer than elsewhere. Is that real, and should Harbor get its own model?"
Q2="Whom should the nurses call first on Monday, and which calls need a clinician's approval?"
Q3="Which of this week's discharges at Pinecrest are high risk, and does the federated model beat Pinecrest's own 90-row model?"
python coordinator.py --planner "$P" --approve ask --question "$Q1" | tee "artifacts/demo/q1_cross_lens_$P.txt"
printf 'y\ny\ny\n' | python coordinator.py --planner "$P" --approve ask --question "$Q2" | tee "artifacts/demo/q2_approved_action_$P.txt"
python coordinator.py --planner "$P" --approve ask --question "$Q3" | tee "artifacts/demo/q3_refusal_$P.txt"
