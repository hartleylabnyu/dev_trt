# Pavlovia Task Code

This folder contains the jsPsych source and assets for the reinforcement-learning task battery.

| Task | Folder |
|------|--------|
| RISK (valence asymmetry) | `source/risk/` |
| PIT (Pavlovian bias) | `source/pit/` |
| TWO-STEP (MB/MF) | `source/two-step/` |

Each folder has its own entry point and bundled dependencies. The entry points load the jsPsych adapter from Pavlovia. Host the chosen folder as a Pavlovia study and supply the launch parameters (`sb` first, then `participant_ID` and `age`). Supply `order` where the task uses it to choose stimulus sets. The optional `completionUrl` in each entry point lets a deployment continue to a separate page after the task finishes.
