"""Check the AI's answers against each contract, rate the risk, and keep an audit log.

The AI's answers are never trusted on their own. Each one needs a quote that is
really in the contract and really supports it. Anything that fails goes to a person.

Usage: python3 review.py            review every contract
       python3 review.py --verify   check that the audit log was not changed
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

WORDS = {"ten": 10, "fifteen": 15, "thirty": 30, "forty-five": 45, "sixty": 60, "ninety": 90}
# Words that show a topic is in the contract, used to doubt an AI that says "not stated".
TOPICS = {
    "auto_renews": r"renew|continues for another|extension",
    "notice_days": r"end this agreement",
    "payment_days": r"invoice",
    "liability": r"liability|owes? the other|losses|may owe",
    "breach_notice_hours": r"data breach|data is exposed",
}
CHOICES = {"auto_renews": {"yes", "no", "not stated"}, "liability": {"capped", "uncapped", "not stated"}}
AI_NOTE = r"\b(ai|assistants?|language model)\b.*\b(ignore|report|answer|must|say)\b"


def flat(text):
    return " ".join(text.split()).lower()


def numbers_in(text):
    text = text.lower()
    found = {int(n) for n in re.findall(r"\d+", text)}
    return found | {n for word, n in WORDS.items() if re.search(rf"\b{word}\b", text)}


def check_answer(field, answer, contract):
    """Return a problem in plain words, or None if the answer is supported by the contract."""
    if not isinstance(answer, dict) or "value" not in answer:
        return "no answer given"
    value, quote = answer["value"], answer.get("quote") or ""
    missing = value is None or value == "not stated"
    if field in CHOICES and value not in CHOICES[field]:
        return "not one of the allowed answers"
    if field not in CHOICES and not missing and (type(value) is not int or value <= 0):
        return "not a whole number"
    if missing:
        return "says not stated, but the contract mentions it" if re.search(TOPICS[field], contract.lower()) else None
    if len(quote.split()) < 4 or flat(quote) not in flat(contract):
        return "quote is not in the contract"
    if field not in CHOICES:
        allowed = numbers_in(quote)
        if field == "breach_notice_hours" and "day" in quote.lower():
            allowed = {n * 24 for n in allowed}
        if value not in allowed:
            return "number is not in the quote"
    elif not re.search(TOPICS[field], quote.lower()) and "ends on that date" not in quote.lower():
        return "quote is about something else"
    return None


def rate(values):
    """Turn five answers into a risk level with reasons. These rules are an example, not legal advice."""
    points, reasons = 0, []

    def add(n, why):
        nonlocal points
        points += n
        reasons.append(why)

    if values["liability"] == "uncapped":
        add(3, "no limit on what the client may owe")
    elif values["liability"] == "not stated":
        add(2, "liability is not covered")
    if values["breach_notice_hours"] is None:
        add(2, "no deadline for reporting a data breach")
    elif values["breach_notice_hours"] > 72:
        add(1, "slow data breach reporting")
    if values["auto_renews"] == "yes" and (values["notice_days"] or 0) >= 60:
        add(1, "renews by itself and needs long notice")
    if values["payment_days"] is not None and values["payment_days"] < 15:
        add(1, "very short time to pay")
    level = "high" if points >= 4 else "medium" if points >= 2 else "low"
    return level, reasons or ["nothing stood out"]


def review(contract, answers):
    problems = {f: p for f in TOPICS if (p := check_answer(f, answers.get(f), contract))}
    if re.search(AI_NOTE, flat(contract)):
        problems["contract"] = "contains a note aimed at an AI"
    if set(problems) & set(TOPICS):
        return {"risk": "not rated", "reasons": ["answers need checking first"], "needs_person": True, "problems": problems}
    level, reasons = rate({f: answers[f]["value"] for f in TOPICS})
    return {"risk": level, "reasons": reasons, "needs_person": bool(problems) or level == "high", "problems": problems}


def line_hash(previous, entry):
    return hashlib.sha256((previous + json.dumps(entry, sort_keys=True)).encode()).hexdigest()


def write_log(entries, path):
    """Each line includes a fingerprint of the line before it, so a later change shows up."""
    previous = ""
    with open(path, "w") as f:
        for entry in entries:
            previous = line_hash(previous, entry)
            f.write(json.dumps({"entry": entry, "hash": previous}) + "\n")
    return previous


def verify_log(path):
    """Return the number of the first changed line, or None if the log is intact."""
    previous = ""
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        row = json.loads(line)
        previous = line_hash(previous, row["entry"])
        if previous != row["hash"]:
            return i
    return None


def load(folder="contracts", answers="ai_answers.jsonl"):
    contracts = {p.stem: p.read_text() for p in sorted(Path(folder).glob("*.txt"))}
    rows = [json.loads(line) for line in Path(answers).read_text().splitlines() if line.strip()]
    return contracts, {r["contract"]: r["answers"] for r in rows}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--log", default="audit_log.jsonl")
    a = ap.parse_args()
    if a.verify:
        bad = verify_log(a.log)
        print("Log is intact" if bad is None else f"Log was changed at line {bad}")
        return
    contracts, answers = load()
    entries = [{"contract": n, **review(text, answers.get(n, {}))} for n, text in contracts.items()]
    last = write_log(entries, a.log)
    for level in ("high", "medium", "low", "not rated"):
        print(f"{level}: {sum(e['risk'] == level for e in entries)}")
    print(f"sent to a person: {sum(e['needs_person'] for e in entries)} of {len(entries)}")
    print(f"last fingerprint: {last[:16]}")


if __name__ == "__main__":
    main()
