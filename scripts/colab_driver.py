# Copy of runs/driver.py as it ran in Colab on 19 Dec 2026. Only these comment lines were added.
# Started from /content/artpair with SUBQ_API_KEY in the environment, after the 309-patent step
# had been launched by hand: python -m obf.eval --split eval --condition A --limit 4 --shard 3/4
# --corpus-limit 309. `--limit 4 --shard 3/4` selects the one application 13330607.
"""Size steps, then the batch. Stops with one clear line if anything is off."""
import re, shutil, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, '/content/artpair')
from obf import _completed

LOGS = Path('runs/logs')
HERO = ['--limit', '4', '--shard', '3/4']   # application 13330607 only
APP_TOKENS = 4423        # application + task text: 3,841,435 - 3,837,012 from the dry run
FULL_ESTIMATE = 3841435
WINDOW, OUTPUT_ROOM = 4000000, 60000


def say(msg):
    line = time.strftime('%H:%M:%S ') + msg
    print(line, flush=True)
    with open(LOGS / 'driver.log', 'a') as f:
        f.write(line + '\n')


def start(name, condition, args):
    log = open(LOGS / (name + '.log'), 'w')
    cmd = [sys.executable, '-m', 'obf.eval', '--split', 'eval', '--condition', condition, *args]
    return subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)


def ratio(name):
    text = (LOGS / (name + '.log')).read_text(errors='replace')
    est = re.search(r'Corpus: \d+ patents, ~([\d,]+) tokens', text)
    got = re.search(r' in=([\d,]+) ', text)
    if not (est and got):
        return None
    e = int(est[1].replace(',', '')) + APP_TOKENS
    g = int(got[1].replace(',', ''))
    say(f'{name}: estimated {e:,} billed {g:,} ratio {g / e:.4f}')
    return g / e


def stop(msg):
    say('DRIVER STOPPED: ' + msg)
    sys.exit(1)


say('driver started')
while subprocess.run(['pgrep', '-f', 'corpus-limit 309'], capture_output=True).stdout.strip():
    time.sleep(5)
r1 = ratio('step0309')
if r1 is None:
    stop('1M step returned no usage, see runs/logs/step0309.log')
steps = {'step0618': '618', 'step0927': '927'}
running = [start(n, 'A', HERO + ['--corpus-limit', k]) for n, k in steps.items()]
for p in running:
    p.wait()
rs = [ratio(n) for n in steps]
if None in rs:
    stop('2M or 3M step returned no usage')
full = int(FULL_ESTIMATE * max([r1, *rs]))
say(f'projected full-size input {full:,} tokens')
if full + OUTPUT_ROOM > WINDOW:
    stop(f'projected {full:,} leaves no room in the {WINDOW:,} window, refit needed')
start('full_hero', 'A', HERO).wait()
if ratio('full_hero') is None:
    stop('full-size call failed, see runs/logs/full_hero.log')

say('batch: whole-corpus arm in 5 streams, retrieval arm in 3')
a = [start(f'A{i}', 'A', ['--shard', f'{i}/5']) for i in range(5)]
with open(LOGS / 'B_dry.log', 'w') as log:
    subprocess.call([sys.executable, '-m', 'obf.eval', '--split', 'eval', '--condition', 'B', '--dry-run'], stdout=log, stderr=subprocess.STDOUT)
b = [start(f'B{i}', 'B', ['--shard', f'{i}/3']) for i in range(3)]
for p in a + b:
    p.wait()
say('streams finished, clearing failed attempts and writing final files')
for d in Path('runs/savant').iterdir():
    if d.is_dir() and not _completed(d / 'response.json'):
        shutil.rmtree(d)
for c in 'AB':
    say(f'final {c}: exit {start("final_" + c, c, []).wait()}')
say('DRIVER DONE')
