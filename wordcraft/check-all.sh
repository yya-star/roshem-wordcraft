#!/bin/bash
# בדיקת התיקונים לעברית בלי לבנות את התוכנה; הסיכום ב־check-all.log
cd "$(dirname "$0")"; : > check-all.log
step() { local name=$1; shift; bash check.sh "$@" > "check-$name.log" 2>&1; echo "$name: exit $? | $(grep -E '^test result|^error' "check-$name.log" | head -3 | tr '\n' ' ')" >> check-all.log; }
step doc test wordcraft-doc
step engine test wordcraft-engine
step layout test wordcraft-layout
step ui check wordcraft-ui-egui
