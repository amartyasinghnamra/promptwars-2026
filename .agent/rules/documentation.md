# Documentation and progress rule

`PROJECT_PROGRESS.md` is the sole project status source of truth. Update it at session start when stale, task transitions, test runs, commits, pushes, deployments, rollbacks and session end.

Use task statuses: BACKLOG, READY, IN_PROGRESS, BLOCKED, IN_REVIEW, DONE, DEFERRED. Do not mark DONE without acceptance evidence.

Maintain:
- current milestone and next action;
- task IDs, priority, requirement IDs and acceptance criteria;
- completed/active/blocked work;
- bugs and risks;
- test commands and actual results;
- branch, latest commit and remote push status;
- public URL, deployment commit and smoke-test result;
- decisions needed from human.

Keep requirements traceable from SRS to user stories, implementation and tests. Unknowns are `OPEN QUESTION` or `ASSUMPTION`, never invented facts.

At session end, record completed work, unfinished work, test results, commit, push status, deployment, risks and next exact action. Do not create a competing progress tracker.
