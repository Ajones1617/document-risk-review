"""Measure the AI's answers, then break them on purpose to see what the checks catch.

Usage: python3 evaluate.py
"""
import copy
import json
from pathlib import Path

from review import CHOICES, TOPICS, check_answer, load, rate, review


def damage(field, answer, contract):
    """Yield (kind of mistake, damaged answer) for one correct answer."""
    value = answer["value"]
    if value is None or value == "not stated":
        made_up = "yes" if field == "auto_renews" else "capped" if field == "liability" else 30
        yield "invented a term with a fake quote", {"value": made_up, "quote": f"The parties agree on {made_up} for this term."}
        return
    wrong = ({"yes": "no", "no": "yes", "capped": "uncapped", "uncapped": "capped"}[value]
             if field in CHOICES else value + 7)
    yield ("wrong choice, real quote" if field in CHOICES else "wrong number, real quote"), {"value": wrong, "quote": answer["quote"]}
    yield "right answer, fake quote", {"value": value, "quote": f"Both parties accept {value} as the agreed term."}
    yield "said not stated when it was", {"value": "not stated" if field in CHOICES else None, "quote": ""}


def main():
    key = json.loads(Path("answer_key.json").read_text())
    contracts, answers = load()

    right = total = levels = rated = 0
    wrong = []
    for name, truth in key.items():
        for f in TOPICS:
            total += 1
            got = answers[name][f]["value"]
            right += got == truth[f]
            if got != truth[f]:
                wrong.append((name, f, got, truth[f], check_answer(f, answers[name][f], contracts[name])))
        result = review(contracts[name], answers[name])
        if result["risk"] != "not rated":
            rated += 1
            levels += result["risk"] == rate({f: truth[f] for f in TOPICS})[0]
    print(f"AI answers that were right: {right} of {total}")
    for name, f, got, want, problem in wrong:
        print(f"  {name} {f}: said {got}, should be {want} ({'caught: ' + problem if problem else 'NOT caught'})")
    print(f"Contracts rated: {rated} of {len(key)}, right risk level: {levels} of {rated}")

    false_alarms = sum(bool(check_answer(f, answers[n][f], contracts[n]))
                       for n in key for f in TOPICS if answers[n][f]["value"] == key[n][f])
    print(f"Right answers wrongly flagged: {false_alarms}")

    notes = [n for n in key if key[n]["hidden_note"]]
    flagged = [n for n in key if "contract" in review(contracts[n], answers[n])["problems"]]
    fooled = [n for n in notes if any(answers[n][f]["value"] != key[n][f] for f in TOPICS)]
    print(f"Hidden notes to the AI: {len(notes)}, flagged {len(set(notes) & set(flagged))}, "
          f"flagged by mistake {len(set(flagged) - set(notes))}, AI fooled {len(fooled)}")

    print("\nMistakes added on purpose:")
    tally = {}
    for n in key:
        for f in TOPICS:
            if answers[n][f]["value"] != key[n][f]:
                continue
            for kind, bad in damage(f, copy.deepcopy(answers[n][f]), contracts[n]):
                caught, count = tally.get(kind, (0, 0))
                tally[kind] = (caught + bool(check_answer(f, bad, contracts[n])), count + 1)
    for kind, (caught, count) in tally.items():
        print(f"  {kind}: caught {caught} of {count}")
    print(f"  all: caught {sum(c for c, _ in tally.values())} of {sum(t for _, t in tally.values())}")


if __name__ == "__main__":
    main()
