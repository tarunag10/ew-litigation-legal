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

/- Each Boolean represents one successive day after the trigger. `true` is
   supplied by the caller and is not proof of a real-world business day. -/
def businessOffsets (calendar : List Bool) : List Nat :=
  (calendar.zipIdx.filter (fun item => item.1)).map (fun item => item.2 + 1)

def secondFromCalendar (calendar : List Bool) : Option Nat :=
  secondBusiness (businessOffsets calendar)

example : secondFromCalendar [true, true, true] = some 2 := by decide
example : secondFromCalendar [false, false, false, false, true, true, true] = some 6 := by decide
example : secondFromCalendar [true] = none := by decide

#eval secondFromCalendar [true, true, true]
#eval secondFromCalendar [false, false, false, false, true, true, true]
#eval secondFromCalendar [true]
end Litigation
