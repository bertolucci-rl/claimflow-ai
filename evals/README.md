# Public evaluation design

`scenarios.json` is the historical 28-family scenario specification. P5's
versioned [development dataset](conversation/dev_v1.json) covers 12 families
through the compiled graph and simulated dialogue. Run it with
`python -m evals.conversation.run`. The [reserved set](conversation/holdout_v1.json)
is excluded from the runner. The evaluation supplies test inputs to the graph
and scores the returned values externally. See [evaluation plan](../docs/evaluation_plan.md).
