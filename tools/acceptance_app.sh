#!/bin/bash
# Abnahmetest der installierten App (Spec §11, Punkte 1–2):
#   Start aus /Applications (startet automatisch) → erster Tick, quit → keine Prozesse übrig — 3×.
# Aufruf: tools/acceptance_app.sh [max_sekunden_bis_erster_tick]
set -u
LIMIT="${1:-75}"
APP="/Applications/BlenderMind.app"
RUNS="$HOME/Library/Application Support/BlenderMind/runs"
FAILS=0

leftover() {
  local pat="$1"
  pgrep -fl "$pat" 2>/dev/null | grep -v "acceptance_app" | grep -v "pgrep" || true
}
check_clean() {
  local pat="$1" label="$2" out
  out="$(leftover "$pat")"
  if [ -n "$out" ]; then
    echo "FAIL $label: Prozesse übrig:"
    echo "$out" | cut -c1-140
    FAILS=$((FAILS + 1))
  else
    echo "PASS $label: keine Prozesse übrig"
  fi
}

# Vorbedingung: saubere Ausgangslage
pkill -f "$APP" 2>/dev/null
pkill -f "llama-server" 2>/dev/null
pkill -f "Blender.app/Contents/MacOS/Blender" 2>/dev/null
sleep 1
if [ -n "$(leftover "$APP")" ] || [ -n "$(leftover "llama-server")" ]; then
  echo "FAIL Vorbedingung: Prozesse laufen noch"; exit 1
fi

for i in 1 2 3; do
  BEFORE=$(ls "$RUNS" 2>/dev/null | wc -l | tr -d ' ')
  T0=$(date +%s)
  open -g -a "$APP" --env BM_NO_FOREGROUND=1 --env BM_SKIP_MENU=1   # still + direkt starten (ohne Kartenmenü)
  OK=0
  NEW=""
  for _ in $(seq 1 "$LIMIT"); do
    sleep 1
    NEW="$(ls -t "$RUNS" 2>/dev/null | head -1)"
    NOW=$(ls "$RUNS" 2>/dev/null | wc -l | tr -d ' ')
    if [ -n "$NEW" ] && [ "$NOW" -gt "$BEFORE" ] && [ -s "$RUNS/$NEW/log.jsonl" ]; then
      if [ "$(wc -l < "$RUNS/$NEW/log.jsonl" | tr -d ' ')" -ge 1 ]; then OK=1; break; fi
    fi
  done
  T1=$(date +%s)
  DT=$((T1 - T0))
  if [ "$OK" = 1 ] && [ "$DT" -le 60 ]; then
    echo "PASS Lauf $i: erster Tick nach $DT s ($NEW)"
  elif [ "$OK" = 1 ]; then
    echo "WARN Lauf $i: erster Tick nach $DT s (> 60 s) ($NEW)"
    FAILS=$((FAILS + 1))
  else
    echo "FAIL Lauf $i: kein erster Tick binnen $LIMIT s"
    FAILS=$((FAILS + 1))
  fi
  # ein paar Sekunden laufen lassen, damit auch Modell/Blender aktiv sind
  sleep 10
  # Beenden wie ein Nutzer: ⌘Q / App quit (Blender reflektiert + speichert, max. 8 s)
  osascript -e 'tell application "BlenderMind" to quit' >/dev/null 2>&1 || true
  sleep 28
  check_clean "$APP" "Lauf $i App beendet"
  check_clean "Blender.app/Contents/MacOS/Blender" "Lauf $i Blender"
  check_clean "llama-server" "Lauf $i llama-server"
done

echo "FAILS=$FAILS"
[ "$FAILS" = 0 ]
