# Re-checking the Lean proofs in Anthropic's crypto-notes

**@@HEADLINE@@**

Anthropic released [crypto-notes](https://github.com/anthropics/crypto-notes) on 22 December 2026. It holds 222 research notes written by Claude, and all but 18 are theory papers with proofs in Lean 4. Its index of the complexity notes starts with a problem in P that has no circuits of linear size, a proof of the Aaronson-Ambainis conjecture, one simple algorithm for every tractable constraint satisfaction problem, and a proof that no algorithm recognizes the 4-sphere.

I'm interested in what kinds of evidence let a person trust AI work that is beyond their own expertise, and this release is a large public example of one answer. @@RAN@@

| Measure | As of @@STAMP@@ |
|---|---|
@@FAILROW@@| Theorems that pass, several per note | @@THEOREMS@@ |
| Planted faults rejected, three per check | @@CONTROLS@@ of @@CONTROLS@@ |
| Elapsed time, with several notes checked at once | @@WALL@@ |
| Processor time | @@CPUH@@ hours |

## The circuit result, as Lean prints it

Note 139 is titled "P does not have circuits of linear size". Its check took 6.5 minutes here, with 368 modules compiled from source.

```lean
def Superlinear.NoLinearCircuits : Prop :=
∃ L ∈ Complexity.P, ∀ (C : ℕ), L ∉ Complexity.SIZE fun n => C * n

'Superlinear.no_linear_circuits' depends on axioms: [propext, Classical.choice, Quot.sound]
```

Those are Lean's three standard axioms, the same ones Mathlib relies on. That output comes from [`scripts/axioms.py`](scripts/axioms.py), a separate script in this repository that uses only Lean's own commands. It imports the modules that the run compiled, runs Lean's `#print axioms` on each main theorem and prints the proposition the theorem proves. @@AXIOMS@@ The printed statements are in [`spark-run/results/axioms/`](spark-run/results/axioms), one file per note.

## How Anthropic's checker works

Lean is a proof language with a small core, the kernel, and the kernel accepts a proof only when every step follows. Anthropic's checker is [`check.py`](https://github.com/anthropics/crypto-notes/blob/main/notes/000017-index-of-encryption-and-complexity-notes/lean/check.py) in note 17, and the README beside it describes each step.

The checker builds a paper's proofs from source and refuses the shortcuts that let a Lean file skip a proof, such as `sorry`, an added axiom or compiled code standing in for a proof. It builds the paper's definitions and statements a second time in an empty folder, where no proof file is present. Then the kernel checks every theorem again on top of Mathlib, Lean's mathematics library. A theorem passes only if it proves the exact statement named for it and uses nothing beyond the three standard axioms.

Before it reports a result, the checker plants a wrong proof, a theorem restated as `True` and an ill-typed definition, and each one has to be rejected in every check.

@@SELFTEST@@

## Results for the notes the index starts with

@@FEATURED@@

Every checked note has a row in [RESULTS.md](RESULTS.md), and its complete checker output is in [`spark-run/logs/papers/`](spark-run/logs/papers). @@TYPICAL@@@@LIBS@@

The other 18 notes are the index and the applied work, such as the ML-KEM and ML-DSA code and the reviews of Bitcoin and Zcash designs. Each of those has its own `check.sh` and toolchain, and this run covers the theory notes.

## What a pass means

A pass means that Lean's kernel accepted a proof of the statement as the note wrote it. It is evidence about the proofs. Whether each statement says what the paper's prose says is for a person to judge by reading it, and the statements are in [`spark-run/results/axioms/`](spark-run/results/axioms) for that. The README in each note's `lean` folder says how much of its paper the Lean proofs cover.

The part a person has to read is small next to the proofs. Each note names the few files that hold its definitions and the statements of its theorems. Everything else is proof, and the kernel checks that. For the circuit note above that comes to 5 files and 353 lines, with 1,375 more lines in the shared library, while the note's own Lean files run to @@LEAN139@@ lines. @@TRUSTED@@

A pass also says nothing about whether a result can be used. [What each note says about itself](WHAT-THE-NOTES-SAY.md) puts the title of each note beside the sentence on its own front page about that.

## How to run it

You need Docker and about 25 GB of disk. The image holds Lean 4.34.1 and Mathlib at the commit the notes pin (`d13f23b`), with Mathlib's compiled modules.

```bash
git clone https://github.com/anthropics/crypto-notes repo
git -C repo checkout a9d52cd52f439085d5bcb306a8c318cd258878e9
docker build -t cn-lean:4.34.1 docker
python3 scripts/make_queue.py repo queue.txt
scripts/start_runner.sh
python3 scripts/collate.py repo results/papers.jsonl --summary
scripts/run_axioms.sh              # axioms and statement for each theorem that passed
```

The runner checks five notes at a time with four Lean processes each, and `scripts/start_runner.sh 0-15 48g` limits it to those cores and that much memory. Your run writes to `results/` and `logs/`. My run's records are in [`spark-run/`](spark-run), with versions and the exact container in [`spark-run/results/environment.txt`](spark-run/results/environment.txt). @@MACHINES@@

I'm Jason Phillip, an AI systems architect and the founder of [Tychon AI](https://tychonai.com). You can reach me through my [personal site](https://jasonphillip.com), [LinkedIn](https://www.linkedin.com/in/jasonphillip/) or [X](https://x.com/jasonphillip).

The scripts here are under the MIT license. The logs quote statements from crypto-notes, which Anthropic released under MIT or CC0.
