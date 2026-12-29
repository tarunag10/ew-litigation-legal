import Std

namespace Litigation

def secondBusiness (days : List Nat) : Option Nat :=
  match days with
  | _ :: second :: _ => some second
  | _ => none

theorem second_of_two (first second : Nat) (rest : List Nat) :
    secondBusiness (first :: second :: rest) = some second := by
  rfl

theorem extending_coverage_keeps_second (first second : Nat) (rest extra : List Nat) :
    secondBusiness ((first :: second :: rest) ++ extra) =
      secondBusiness (first :: second :: rest) := by
  rfl

theorem insufficient_coverage (first : Nat) :
    secondBusiness [] = none ∧ secondBusiness [first] = none := by
  constructor <;> rfl

/- Each Boolean represents one successive day after the trigger. `true` is
   supplied by the caller and is not proof of a real-world business day. -/
def businessOffsets (calendar : List Bool) : List Nat :=
  (calendar.zipIdx.filter (fun item => item.1)).map (fun item => item.2 + 1)

def secondFromCalendar (calendar : List Bool) : Option Nat :=
  secondBusiness (businessOffsets calendar)

example : secondFromCalendar [true, true, true] = some 2 := by decide
example : secondFromCalendar [false, false, false, false, true, true, true] = some 6 := by decide
example : secondFromCalendar [true] = none := by decide

example : secondFromCalendar [] = none := by decide
example : secondFromCalendar [false, false] = none := by decide

def offsets (xs : List Bool) (start : Nat) : List Nat :=
  ((xs.zipIdx start).filter (fun item => item.1)).map (fun item => item.2 + 1)

theorem offsets_false (xs : List Bool) (s : Nat) :
    offsets (false :: xs) s = offsets xs (s+1) := by
  simp [offsets]

theorem offsets_true (xs : List Bool) (s : Nat) :
    offsets (true :: xs) s = (s+1) :: offsets xs (s+1) := by
  simp [offsets]

theorem offsets_bounds (xs : List Bool) (s k : Nat) (h : k ∈ offsets xs s) :
    s < k ∧ k ≤ s + xs.length := by
  induction xs generalizing s with
  | nil => simp [offsets] at h
  | cons b xs ih =>
    rw [List.length_cons]
    cases b with
    | false =>
      rw [offsets_false] at h
      have := ih (s+1) h
      omega
    | true =>
      rw [offsets_true, List.mem_cons] at h
      rcases h with eq | rest
      · omega
      · have := ih (s+1) rest
        omega

theorem offsets_ordered (xs : List Bool) (s : Nat) :
    (offsets xs s).Pairwise (· < ·) := by
  induction xs generalizing s with
  | nil => simp [offsets]
  | cons b xs ih =>
    cases b with
    | false => rw [offsets_false]; exact ih (s+1)
    | true =>
      rw [offsets_true, List.pairwise_cons]
      exact ⟨fun k h => (offsets_bounds xs (s+1) k h).1, ih (s+1)⟩

theorem offsets_lookup (xs : List Bool) (s j : Nat) :
    s + j + 1 ∈ offsets xs s ↔ xs[j]? = some true := by
  induction xs generalizing s j with
  | nil => simp [offsets]
  | cons b xs ih =>
    cases j with
    | zero =>
      cases b with
      | false =>
        have no : s+1 ∉ offsets xs (s+1) := by
          intro h
          have := (offsets_bounds xs (s+1) (s+1) h).1
          omega
        simp [offsets_false, no]
      | true => simp [offsets_true]
    | succ j =>
      have eq : s + Nat.succ j + 1 = s + 1 + j + 1 := by omega
      have ne : s + Nat.succ j + 1 ≠ s + 1 := by omega
      cases b with
      | false =>
        rw [offsets_false, eq]
        simpa only [List.getElem?_cons_succ] using ih (s+1) j
      | true =>
        rw [offsets_true, List.mem_cons, or_iff_right ne, eq]
        simpa only [List.getElem?_cons_succ] using ih (s+1) j

theorem business_membership (xs : List Bool) (k : Nat) :
    k ∈ businessOffsets xs ↔ 0 < k ∧ k ≤ xs.length ∧ xs[k-1]? = some true := by
  change k ∈ offsets xs 0 ↔ _
  have eq : 0 < k → 0 + (k-1) + 1 = k := by omega
  have h := offsets_lookup xs 0 (k-1)
  constructor
  · intro hk
    have bounds := offsets_bounds xs 0 k hk
    rw [eq bounds.1] at h
    exact ⟨bounds.1, by omega, h.mp hk⟩
  · rintro ⟨pos, _, hday⟩
    rw [eq pos] at h
    exact h.mpr hday

theorem offsets_count (xs : List Bool) (s : Nat) :
    (offsets xs s).length = (xs.filter id).length := by
  induction xs generalizing s with
  | nil => rfl
  | cons b xs ih =>
    cases b <;> simp [offsets_false, offsets_true, ih]

theorem second_none (xs : List Bool) :
    secondFromCalendar xs = none ↔ (xs.filter id).length < 2 := by
  rw [← offsets_count xs 0]
  change secondBusiness (offsets xs 0) = none ↔ _
  cases offsets xs 0 with
  | nil => decide
  | cons a rest =>
    cases rest <;> simp [secondBusiness] <;> omega

theorem selected_second (xs : List Bool) (k : Nat) (h : secondFromCalendar xs = some k) :
    (0 < k ∧ k ≤ xs.length ∧ xs[k-1]? = some true) ∧
    ((businessOffsets xs).filter (fun n => decide (n < k))).length = 1 := by
  have sorted : (businessOffsets xs).Pairwise (· < ·) := offsets_ordered xs 0
  unfold secondFromCalendar at h
  cases eq : businessOffsets xs with
  | nil => simp [eq, secondBusiness] at h
  | cons a rest =>
    cases rest with
    | nil => simp [eq, secondBusiness] at h
    | cons b tail =>
      rw [eq] at h sorted
      change some b = some k at h
      have same := Option.some.inj h
      subst b
      rw [List.pairwise_cons, List.pairwise_cons] at sorted
      have lt : a < k := sorted.1 k (by simp)
      have empty : tail.filter (fun n => decide (n < k)) = [] := by
        apply List.filter_eq_nil_iff.mpr
        intro n hn
        have kn := sorted.2.1 n hn
        simp [Nat.not_lt.mpr (Nat.le_of_lt kn)]
      constructor
      · apply (business_membership xs k).mp
        rw [eq]
        simp
      · simp [lt, empty]

theorem offsets_append (xs ys : List Bool) (s : Nat) :
    offsets (xs ++ ys) s = offsets xs s ++ offsets ys (s + xs.length) := by
  induction xs generalizing s with
  | nil => simp [offsets]
  | cons b xs ih =>
    have eq : s + 1 + xs.length = s + (xs.length + 1) := by omega
    cases b <;> simp only [List.cons_append, offsets_false, offsets_true, List.length_cons, ih, eq]

theorem stable_second (xs ys : List Bool) (k : Nat) (h : secondFromCalendar xs = some k) :
    secondFromCalendar (xs ++ ys) = some k := by
  change secondBusiness (offsets xs 0) = some k at h
  change secondBusiness (offsets (xs ++ ys) 0) = some k
  rw [offsets_append]
  cases eq : offsets xs 0 with
  | nil => simp [eq, secondBusiness] at h
  | cons a rest =>
    cases rest with
    | nil => simp [eq, secondBusiness] at h
    | cons b tail =>
      rw [eq] at h
      exact h

end Litigation
