/-
A narrow abstract model: the caller supplies an already filtered, ordered list
of strictly future business-day offsets. The model does not prove that the list
was constructed correctly, that the underlying dates are holidays or that any
legal rule applies.
-/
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

#eval secondBusiness [1, 2, 3]
#eval secondBusiness [5, 6, 7]
#eval secondBusiness [1]
end Litigation
