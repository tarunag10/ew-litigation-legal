import Litigation

def main (args : List String) : IO Unit := do
  let text ← IO.FS.readFile (args.headD "")
  for line in text.splitOn "\n" do
    if line != "" then
      match line.splitOn ":" with
      | [tag, bits] =>
        let days := bits.toList.map (fun c => c == '1')
        let answer := match Litigation.secondFromCalendar days with
          | some n => toString n
          | none => "none"
        IO.println ("CLOCK:" ++ tag ++ ":" ++ answer)
      | _ => throw (IO.userError "invalid fixture")
