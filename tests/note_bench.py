"""כמה עולה הוספת הערה ב־WordCraft עצמו, בלי חלון ובלי ערוץ: note_bench.py <תיקיית המקור של WordCraft> [docx]
מריץ את הדוגמה note_bench: הערה בסוף, באמצע ובתחילת המסמך, ובודק שהעמודים כמו בעימוד מאפס."""
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
src = Path(sys.argv[1])
if len(sys.argv) > 2:
    doc = Path(sys.argv[2])
else:
    # בלי מסמך: החיבור הגדול של make_docs (3,810 הערות)
    tmp = Path(tempfile.mkdtemp())
    subprocess.run([sys.executable, str(here / 'make_docs.py'), str(tmp)], check=True, stdout=subprocess.DEVNULL)
    doc = tmp / 'big.docx'
# הסקריפט של הפקודות קטן; המסמך נפתח מהקובץ, כך שאין מגבלת 4MB של --script
subprocess.run(['cargo', 'run', '--release', '-j', '2', '-p', 'wordcraft-engine', '--example', 'note_bench', '--',
                str(doc.resolve()), '2', 'end,middle,start', '--verify'], cwd=src, check=True)
