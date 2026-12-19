import Mathlib

/-!
# ModulIsing: the hybrid lemma behind the 192 × C bound

What this file proves, and what it does not.

* `hybrid_bound`: if each of `N` consecutive hybrids changes the adversary's success by at most `ε`,
  the first and last differ by at most `N * ε` (the telescoping step every hybrid argument uses).
* `step_count`: 128 key-row steps and 64 block steps per conversation give 192 steps per conversation.
* `conf_bound`: the two stages together, 192 × C steps, give at most `192 * C * ε`.
* `total_bound`: adding the integrity hop (forgery, at most `δ`) in front.

Not formalised here: that each single step is bounded by one LWE advantage (the reductions in
PROOF_SKETCH.md, "The reduction in detail"), and the Wegman–Carter forgery bound. Those stay
pen-and-paper; this file checks the arithmetic that turns them into the stated bound.

Build: put this file in a Mathlib project (e.g. `lake new mdproof math`) and run `lake build`,
or open it in VS Code with the Lean 4 extension. It must build with no errors and no `sorry`.
-/

namespace ModulIsing

/-- Telescoping hybrid lemma. `p i` is the adversary's success probability in hybrid `i`. -/
theorem hybrid_bound (p : ℕ → ℝ) (ε : ℝ) (N : ℕ)
    (h : ∀ i < N, |p i - p (i + 1)| ≤ ε) :
    |p 0 - p N| ≤ N * ε := by
  induction N with
  | zero => simp
  | succ n ih =>
    have h1 : |p 0 - p n| ≤ n * ε := ih (fun i hi => h i (Nat.lt_succ_of_lt hi))
    have h2 : |p n - p (n + 1)| ≤ ε := h n (Nat.lt_succ_self n)
    calc |p 0 - p (n + 1)| ≤ |p 0 - p n| + |p n - p (n + 1)| := abs_sub_le _ _ _
      _ ≤ n * ε + ε := add_le_add h1 h2
      _ = ((n + 1 : ℕ) : ℝ) * ε := by push_cast; ring

/-- Steps per installation: 128 key rows and at most 64 ciphertext blocks per conversation. -/
theorem step_count (C : ℕ) : 128 * C + 64 * C = 192 * C := by ring

/-- Confidentiality: stage 1 (128 × C key-row steps) and stage 2 (64 × C block steps). -/
theorem conf_bound (p : ℕ → ℝ) (ε : ℝ) (C : ℕ)
    (h : ∀ i < 128 * C + 64 * C, |p i - p (i + 1)| ≤ ε) :
    |p 0 - p (192 * C)| ≤ ((192 * C : ℕ) : ℝ) * ε := by
  have key := hybrid_bound p ε (128 * C + 64 * C) h
  rwa [step_count] at key

/-- The whole bound: the integrity hop (at most `δ`, the forgery probability) in front of the
two stages. `q` is the real game, `p 0` the game after the integrity hop. -/
theorem total_bound (q : ℝ) (p : ℕ → ℝ) (ε δ : ℝ) (C : ℕ)
    (hop : |q - p 0| ≤ δ)
    (h : ∀ i < 128 * C + 64 * C, |p i - p (i + 1)| ≤ ε) :
    |q - p (192 * C)| ≤ δ + ((192 * C : ℕ) : ℝ) * ε := by
  have h2 := conf_bound p ε C h
  calc |q - p (192 * C)| ≤ |q - p 0| + |p 0 - p (192 * C)| := abs_sub_le _ _ _
    _ ≤ δ + ((192 * C : ℕ) : ℝ) * ε := add_le_add hop h2

end ModulIsing
