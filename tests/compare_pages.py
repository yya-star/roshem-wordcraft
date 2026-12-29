"""משווה PDF-ים של אותו מסמך: מספר עמודים, ובאיזה עמוד הציון <n> ובאיזה עמוד תחילת ההערה #n."""
import re, subprocess, sys
CTRL = re.compile('[\u200e\u200f\u202a-\u202e\u2066-\u2069]')
seen = {}
for pdf in sys.argv[1:]:
    t = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', pdf, '-'], capture_output=True).stdout.decode('utf-8')
    ref, note = {}, {}
    pages = CTRL.sub('', t).split('\f')[:-1]
    for p, s in enumerate(pages, 1):
        for a in re.findall(r'[<>]\s*(\d+)\s*[<>]', s): ref.setdefault(int(a), p)
        for a in re.findall(r'#\s*(\d+)|(\d+)\s*#', s): note.setdefault(int(a[0] or a[1]), p)
    off = [(n, ref[n], note[n]) for n in sorted(ref) if n in note and ref[n] != note[n]]
    seen[pdf] = ref
    print(f'{pdf}: pages {len(pages)}, marks {len(ref)}, notes {len(note)}, note starts on another page: {len(off)} {off[:10]}')
names = list(seen)
for other in names[1:]:
    a, b = seen[names[0]], seen[other]
    print(f'marks on a different page, {names[0]} vs {other}:', sum(a[n] != b.get(n) for n in a), 'of', len(a))
