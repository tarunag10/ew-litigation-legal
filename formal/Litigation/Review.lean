import Std

namespace Litigation

inductive Status where
  | pass | pending | failed | stale
  deriving DecidableEq

structure Review where
  task : Nat
  required : List Nat
  readStatus : Nat → Nat → Option Status
  conflict : Bool

def ready (r : Review) : Prop :=
  r.required ≠ [] ∧ r.required.Nodup ∧ r.conflict = false ∧
    ∀ key ∈ r.required, r.readStatus r.task key = some .pass

theorem missing_blocks (r : Review) (key : Nat) (needed : key ∈ r.required)
    (missing : r.readStatus r.task key = none) : ¬ ready r := by
  intro h
  have seen := h.2.2.2 key needed
  rw [missing] at seen
  contradiction

theorem nonpass_blocks (r : Review) (key : Nat) (needed : key ∈ r.required)
    (bad : r.readStatus r.task key ≠ some .pass) : ¬ ready r :=
  fun h => bad (h.2.2.2 key needed)

theorem conflict_blocks (r : Review) (pending : r.conflict = true) : ¬ ready r := by
  intro h
  have hc := h.2.2.1
  rw [pending] at hc
  contradiction

theorem empty_blocks (r : Review) (empty : r.required = []) : ¬ ready r :=
  fun h => h.1 empty

theorem duplicate_blocks (r : Review) (dup : ¬ r.required.Nodup) : ¬ ready r :=
  fun h => dup h.2.1

def mergeBlockers (left right : List Nat) := left ++ right

theorem unresolved_preserved (left right : List Nat) (key : Nat) :
    key ∈ mergeBlockers left right ↔ key ∈ left ∨ key ∈ right := by
  simp [mergeBlockers]

-- There is no notion of external approval in this review model.
inductive Outcome where
  | blocked | provisional | authorised

noncomputable def decideReview (r : Review) : Outcome := by
  classical
  exact if ready r then .provisional else .blocked

theorem no_authorisation (r : Review) : decideReview r ≠ .authorised := by
  unfold decideReview
  split <;> simp

-- The caller has separately established acceptance of one exact transition.
def advance (db : Nat → Nat) (source old newValue : Nat) : Nat → Nat :=
  fun k => if k = source ∧ db k = old then newValue else db k

theorem unrelated_preserved (db : Nat → Nat) (source old newValue k : Nat)
    (other : k ≠ source) : advance db source old newValue k = db k := by
  simp [advance, other]

theorem replay_idempotent (db : Nat → Nat) (source old newValue : Nat) :
    advance (advance db source old newValue) source old newValue =
    advance db source old newValue := by
  funext k
  by_cases ok : k = source ∧ db k = old
  · have first : advance db source old newValue k = newValue := if_pos ok
    change (if k = source ∧ advance db source old newValue k = old then newValue
            else advance db source old newValue k) = advance db source old newValue k
    rw [first]
    split <;> rfl
  · have first : advance db source old newValue k = db k := if_neg ok
    change (if k = source ∧ advance db source old newValue k = old then newValue
            else advance db source old newValue k) = advance db source old newValue k
    rw [first, if_neg ok]

end Litigation
