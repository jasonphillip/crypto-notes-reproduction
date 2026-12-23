# Re-checking the Lean proofs in Anthropic's crypto-notes

**@@HEADLINE@@**

Anthropic released [crypto-notes](https://github.com/anthropics/crypto-notes) on 22 December 2026. It holds 222 research notes written by Claude, and all but 18 are theory papers with proofs in Lean 4. Among the results its index features are a problem in P that has no circuits of linear size, a proof of the Aaronson-Ambainis conjecture, one simple algorithm for every tractable constraint satisfaction problem, and a proof that no algorithm recognizes the 4-sphere.

I'm interested in what kinds of evidence let a person trust AI work that is beyond their own expertise, and this release is a large public example of one answer. So I ran its own checker from source, using Claude Code, on a DGX Spark that Anthropic never touched. The checks ran in a container with no network and a read-only copy of the repository at commit `a9d52cd`.

| | |
|---|---|
| Notes checked | @@DONE@@ of 204 (as of @@STAMP@@) |
| Notes that pass | @@PASSED@@ |
| Theorems that pass, several per note | @@THEOREMS@@ |
| The checker's own planted faults, rejected | @@CONTROLS@@ of @@CONTROLS@@ |
| Time | @@WALL@@ on the clock with up to five notes running at once, @@CPUH@@ hours of processor time |

## What Lean says about the headline result

Note 139 is titled "P does not have circuits of linear size". Its check took 6.5 minutes here, with 368 modules compiled from source and 11 theorems checked. This is the statement as Lean prints it, followed by the axioms its proof depends on.

```lean
def Superlinear.NoLinearCircuits : Prop :=
∃ L ∈ Complexity.P, ∀ (C : ℕ), L ∉ Complexity.SIZE fun n => C * n

'Superlinear.no_linear_circuits' depends on axioms: [propext, Classical.choice, Quot.sound]
```

Those are Lean's three standard axioms, the ones nearly every Lean proof uses. That output comes from [`scripts/axioms.py`](scripts/axioms.py), which is mine and doesn't call Anthropic's script. It imports the modules that the run compiled, runs Lean's `#print axioms` on each main theorem and prints the proposition the theorem proves. @@AXIOMS@@ The printed statements are in [`spark-run/results/axioms/`](spark-run/results/axioms), one file per note.

## What the checker does

Lean is a proof language with a small trusted core, the kernel, and the kernel accepts a proof only when every step follows. Anthropic's checker is [`check.py`](https://github.com/anthropics/crypto-notes/blob/main/notes/000017-index-of-encryption-and-complexity-notes/lean/check.py) in note 17, and the README beside it describes each step.

It builds a paper's proofs from source and refuses the shortcuts that let a Lean file skip a proof, such as `sorry`, an added axiom or compiled code standing in for a proof. It builds the paper's definitions and statements a second time in an empty folder, so they stand on their own apart from the proofs. Then the kernel checks every theorem again on top of Mathlib, Lean's mathematics library. A theorem passes only if it proves the exact statement named for it and uses nothing beyond the three standard axioms.

Before it reports a result, the script plants three faults of its own, which are a wrong proof, a theorem restated as `True` and an ill-typed definition. All three have to be rejected, in every run.

@@SELFTEST@@

## Results

| Note | Result | Theorems | Minutes | Title |
|---:|:---|---:|---:|:---|
@@FEATURED@@

These are the notes that the index features. The full table is in [RESULTS.md](RESULTS.md), the checker's complete output for each note is in [`spark-run/logs/papers/`](spark-run/logs/papers), and [`spark-run/results/papers.tsv`](spark-run/results/papers.tsv) has the timings. @@TYPICAL@@

The other 18 notes are the index and the applied work, such as the ML-KEM and ML-DSA code and the reviews of Bitcoin and Zcash designs. Each of those has its own `check.sh` and toolchain, and this run covers the theory notes.

## What a pass means

A pass means that Lean's kernel accepted a proof of the statement as the note wrote it. It is evidence about the proofs. Whether each statement says what the paper's prose says is a reading job, and every statement is in [`spark-run/results/axioms/`](spark-run/results/axioms) for that. The README in each note's `lean` folder says how much of its paper the Lean proofs cover.

The reading job is small next to the proofs. Each note names the few files a person has to read to know what was proved, which hold its definitions and the statements of its theorems. Everything else is proof, and the kernel checks that. For the circuit note above, the files to read are 5 files and 353 lines, with 1,375 more lines in the shared library, while the note's own Lean files run to @@LEAN139@@ lines. @@TRUSTED@@

## How to run it

You need Docker and about 25 GB of disk. The image holds Lean 4.34.1 and Mathlib at the commit the notes pin (`d13f23b`), with Mathlib's compiled modules.

```bash
git clone https://github.com/anthropics/crypto-notes repo
git -C repo checkout a9d52cd52f439085d5bcb306a8c318cd258878e9
docker build -t cn-lean:4.34.1 docker
python3 scripts/make_queue.py repo queue.txt
scripts/start_runner.sh
python3 scripts/collate.py repo results/papers.jsonl --summary
```

The runner checks five notes at a time with four Lean processes each, and `scripts/start_runner.sh 0-15 48g` limits it to those cores and that much memory. Your run writes to `results/` and `logs/`. The records of mine are in [`spark-run/`](spark-run), with versions and the exact container in [`spark-run/results/environment.txt`](spark-run/results/environment.txt). My machine is an NVIDIA DGX Spark with 20 Arm cores and 128 GB of memory, and the run used 16 to 18 of the cores.

I'm Jason Phillip, an AI systems architect and the founder of [Tychon AI](https://tychonai.com). You can reach me through my [personal site](https://jasonphillip.com), [LinkedIn](https://www.linkedin.com/in/jasonphillip/) or [X](https://x.com/jasonphillip).

The scripts here are under the MIT license. The logs quote statements from crypto-notes, which Anthropic released under MIT or CC0.
