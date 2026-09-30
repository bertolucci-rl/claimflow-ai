# Deterministic core checks

Tests are grouped by facts, revision, temporal policy, policy validation,
assessment, calculation, decision safety, adversarial boundaries, conversation
projection and fixture provenance. I-18/I-19/I-20/I-21 appear explicitly in test names.
Golden timeline and monetary assertions use authored P1 values; they do not invoke
the implementation to produce an expected answer. Property tests complement them.
Tests that deliberately corrupt private storage are fault-injection experiments,
not examples of a supported mutation API.
