"""המתקין האחרון שנבנה מ־next, גם אם לא פורסם: python newest_installer.py <owner/repo>

מדפיס "<מספר ההרצה> <ה־commit>". window-tests.yml מריץ עליו דחיפה שמשנה רק בדיקות. יוצא ב־1 כשאין כזה."""
import json
import subprocess
import sys

NAME, BRANCH = 'Roshem-WordCraft-Setup', 'next'


def newest(artifacts):
    """(מספר ההרצה, ה־commit) או None. ענף next של עותק (fork) הוא לא next שלנו; קובץ שפג תוקפו כבר נמחק."""
    ours = [a for a in artifacts if not a['expired'] and a['workflow_run']['head_branch'] == BRANCH
            and a['workflow_run']['head_repository_id'] == a['workflow_run']['repository_id']]
    if ours:
        run = max(ours, key=lambda a: a['created_at'])['workflow_run']
        return run['id'], run['head_sha']


def listed(repo):
    """כל המתקינים ששמורים ב־GitHub, מכל הענפים (אי אפשר לבקש שם לפי ענף)."""
    out, page = [], 1
    while True:
        r = subprocess.run(['gh', 'api', f'repos/{repo}/actions/artifacts?name={NAME}&per_page=100&page={page}'], stdout=subprocess.PIPE, check=True)
        got = json.loads(r.stdout)['artifacts']
        out += got
        if len(got) < 100:
            return out
        page += 1


if __name__ == '__main__':
    found = newest(listed(sys.argv[1]))
    if not found:
        sys.exit(f'no installer of {BRANCH} is kept on GitHub: push a change of the program to {BRANCH}')
    print(*found)
