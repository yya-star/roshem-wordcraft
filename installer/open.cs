// מה ש"פתח באמצעות" מריץ. Windows מציג שם את השם והסמל של הקובץ שמופעל, ועם pythonw.exe היה כתוב "Python".
// נבנה בתוך roshem.iss, עם הקומפיילר שיש בכל Windows (C# 5)
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("רושםקראפט")]
[assembly: AssemblyProduct("רושםקראפט")]

static class Open
{
    static void Main(string[] files)
    {
        string home = AppDomain.CurrentDomain.BaseDirectory;
        string line = "-X utf8 \"" + Path.Combine(home, @"bridge\main.py") + "\"";
        foreach (string file in files) line += " \"" + file + "\"";
        try
        {
            Process.Start(new ProcessStartInfo(Path.Combine(home, @"python\pythonw.exe"), line) { UseShellExecute = false });
        }
        catch (Exception e)
        {
            MessageBox.Show("רושםקראפט לא נפתח. כדאי להתקין אותו שוב.\n\n" + e.Message, "רושםקראפט", MessageBoxButtons.OK,
                MessageBoxIcon.Warning, MessageBoxDefaultButton.Button1, MessageBoxOptions.RtlReading | MessageBoxOptions.RightAlign);
        }
    }
}
