# Tools

Each tool is a standalone Python script. Run `python3 tools/NAME.py selftest`
first; every tool has one.

| Tool | Question it answers |
| --- | --- |
| `repair_ledger.py` | seal/verify/flip a file; measure repair rate and limits |
| `adversary.py` | exhaustive worst-case search by bit weight |
| `checker_ledger.py` | exact negative vs weak positive of a real checker |
| `contract_ledger.py` | output-as-datum checker and its blind spot |
| `price_of_zero.py` | cost of the block; crossover with repetition |
| `selfhash_demo.py` | why the datum is a sidecar, not a self-hash |
| `audit_chain.py` | hash-chained log; first broken link |
| `cost_of_error.py` | cost of a false accept vs a false refuse |
| `one_datum.py` | one datum decoded by several bindings |
| `keep_or_discard.py` | correct-and-keep vs detect-and-discard |
| `file_flip_curve.py` | formula checked against a real file |
| `selection_trial.py` | selection is not repair (synthetic model) |

Commands:

```sh
python3 tools/repair_ledger.py selftest
python3 tools/repair_ledger.py seal FILE
python3 tools/repair_ledger.py verify FILE.ecc
python3 tools/adversary.py block
python3 tools/adversary.py file 16 3
python3 tools/checker_ledger.py run bindings/python/ecc.py 4000
python3 tools/contract_ledger.py run 400 1
python3 tools/price_of_zero.py table 1e-4
python3 tools/price_of_zero.py crossover
python3 tools/price_of_zero.py target 1e-9 4096
python3 tools/selfhash_demo.py demo
python3 tools/audit_chain.py build 10 chain.json
python3 tools/audit_chain.py verify chain.json
python3 tools/cost_of_error.py compare 1000 1 1e-4
python3 tools/one_datum.py run
python3 tools/keep_or_discard.py compare 1e-4 256
python3 tools/file_flip_curve.py curve 256 1e-4 300
```
