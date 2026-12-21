# Document risk review

Claude reads contracts and answers questions about them. This project checks those answers against the contract, rates the risk and sends anything doubtful to a person.

## The problem

AI can pull terms out of a contract in seconds, but it can also get one wrong and sound sure. Someone relying on the answer needs a way to tell. Documents can even carry hidden notes that tell an AI what to say.

## What it does

1. Claude reads each contract and gives five answers, each with the exact sentence that supports it. The instructions are in `prompt.md`.
2. The code checks that each sentence is really in the contract and that any number matches it.
3. Contracts that pass get a risk level: high, medium or low, with reasons.
4. A person gets every high-risk contract, every failed check and every contract with a note aimed at an AI.
5. Each decision goes in an audit log that shows if someone changes a line later.

## Results

I ran it on 40 made-up contracts, with five answers for each.

| | Result |
| --- | --- |
| Claude's answers that were right | 200 of 200 |
| Contracts sent to a person | 11 of 40 |
| Hidden notes to the AI that were flagged | 4 of 4, and Claude wasn't fooled by any |
| Right answers flagged by mistake | 3, all in contracts with a hidden note |

Claude made no mistakes on this set, so I broke its answers on purpose to test the checks.

| Mistake added on purpose | Caught |
| --- | --- |
| Invented a term with a fake quote | 39 of 39 |
| Right answer, fake quote | 161 of 161 |
| Said "not stated" when it was there | 161 of 161 |
| Wrong number, real quote | 101 of 101 |
| Wrong choice (yes or no, capped or uncapped), real quote | 0 of 60 |

**What it misses:** if the AI quotes the right sentence but reads it backwards, like saying a contract doesn't renew when it does, the checks don't notice. A second, separate read of those answers would be the next step.

**How far to trust this:** the contracts are short, clean and invented, and the checks were written with them in mind. Real contracts are longer and messier, so I would expect mistakes there. The risk rules are an example and not legal advice.

## The data

Every contract, company and term is made up by `make_contracts.py`, which also writes the answer key. No real client or document appears. Claude read the contracts without seeing the key, and its answers are saved in `ai_answers.jsonl`, so you can run everything without an AI account.

## Run it

Needs Python 3.12 or newer and nothing else.

```bash
python3 review.py
python3 review.py --verify
python3 evaluate.py
python3 -m unittest
```

## Files

- `prompt.md`: the instructions Claude was given
- `contracts/`: 40 made-up contracts
- `ai_answers.jsonl`: Claude's answers
- `review.py`: checks the answers, rates the risk and writes the log
- `evaluate.py`: measures the results above
- `make_contracts.py` and `answer_key.json`: the made-up data and the correct answers
- `test_review.py`: 12 tests

The log can't stop someone from rewriting the whole file. Keeping the last fingerprint somewhere else would show that too.

## About this project

This is a fresh, small version of a kind of workflow I've built before, with all names and data made up. I used Claude as a coding assistant, as well as to read the contracts.
