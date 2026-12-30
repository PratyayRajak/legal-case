"""Exploratory transfer probes. Keep separate from the development suite."""
from scripts.status_study import Case, evaluate


def probes() -> list[Case]:
    return [
        Case("en", "reported", {1: "The clerk recalled that the appeal was dismissed."}, None),
        Case("hi", "reported", {1: "वादी के अनुसार आवेदन खारिज किया गया था।"}, None),
        Case("en", "ambiguous", {1: "The appeal is dismissed in part."}, None),
        Case("hi", "ambiguous", {1: "अपील आंशिक रूप से स्वीकार की जाती है।"}, None),
        Case("en", "paraphrase", {1: "The petition succeeds."}, "allowed", "petition succeeds"),
        Case("hi", "paraphrase", {1: "आवेदन मंजूर किया जाता है।"}, "allowed", "आवेदन मंजूर"),
        Case("en", "prior", {1: "Prior order: The claim was dismissed.", 2: "Decision: The claim is granted."},
             "allowed", "claim is granted"),
        Case("hi", "prior", {1: "पूर्व कार्यवाही", 2: "अपील खारिज की जाती है।", 3: "निर्णय: अपील स्वीकार की जाती है।"},
             "allowed", "अपील स्वीकार"),
    ]


if __name__ == "__main__":
    import json
    print(json.dumps([evaluate(c) for c in probes()], indent=2, ensure_ascii=False))
