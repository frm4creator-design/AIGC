"""Learn literal alternatives for protected phrases from fictional reviewer examples.
The learning target is a checklist. There is no network, model call, or file mutation.
"""
import json
import re
from pathlib import Path

DATA = Path(__file__).with_name("captions.json")


def normalize(s):
    return " " + " ".join(re.findall(r"[a-z]+|[0-9]+", s.casefold())) + " "


def learn(pairs):
    options = {}
    for key, variant, approved in pairs:
        if approved:
            options.setdefault(key, set()).add(variant)
    return options


def flag(locks, cue, options):
    line = normalize(cue)
    return any(not any(normalize(form) in line for form in {term} | options.get(term, set()))
               for term in locks)


def evaluate(rows, options):
    missed, unnecessary, caught = [], [], []
    for name, locks, cue, needs_review in rows:
        flagged = flag(locks, cue, options)
        if needs_review and flagged:
            caught.append(name)
        elif needs_review:
            missed.append(name)
        elif flagged:
            unnecessary.append(name)
    return dict(caught=caught, missed=missed, unnecessary=unnecessary)


def trial(data):
    strict = evaluate(data["checks"], {})
    learned = evaluate(data["checks"], learn(data["examples"]))
    better = (not learned["missed"] and not learned["unnecessary"]
              and (strict["missed"] or strict["unnecessary"]))
    return {"literal": strict, "with_examples": learned,
            "decision": "propose for review" if better else "hold"}


if __name__ == "__main__":
    print(json.dumps(trial(json.loads(DATA.read_text(encoding="utf-8"))), indent=2))
