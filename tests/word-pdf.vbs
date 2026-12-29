' cscript //nologo word-pdf.vbs in.docx out.pdf - a separate hidden Word instance, read-only
Option Explicit
Dim w, d, t
Set w = CreateObject("Word.Application")
w.Visible = False
w.DisplayAlerts = 0
t = Timer
Set d = w.Documents.Open(WScript.Arguments(0), False, True)
d.Repaginate
WScript.Echo "pages=" & d.ComputeStatistics(2) & " notes=" & d.Footnotes.Count & " sec=" & Round(Timer - t, 1)
d.SaveAs2 WScript.Arguments(1), 17
WScript.Echo "pdf sec=" & Round(Timer - t, 1)
d.Close 0
w.Quit 0
