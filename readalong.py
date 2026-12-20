#!/usr/bin/env python3
"""read-along: turn study notes and narration audio into a page where the line being read lights up.

    python readalong.py script NOTES.md     write the narration text for each card (to record or feed to a TTS)
    python readalong.py tts NOTES.md        optional: make the narration with the open Kokoro voice model
    python readalong.py build NOTES.md      time the audio against the narration and build site/index.html

Notes format (Markdown-like):

    # Page title
    > One-line subtitle
    ## [Chip] Section name
    ### Card title
    say: Optional narration for the card title.
    - A line, with **bold**, ==highlight==, `code` and ((a gray note))
      say: What is read aloud for this line. Leave it out to read the line as written.
    ! A trap line
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
PALETTE = ['#6AA8FF', '#B794FF', '#38D6E8', '#4ADE80', '#FF6B9D', '#FF9550', '#AAB6D3', '#FFC940']
AUDIO_EXT = ('.mp3', '.wav', '.m4a', '.ogg', '.flac')


# ----------------------------------------------------------------------------- notes

def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:48] or 'card'


def inline(text):
    """Notes markup -> safe HTML."""
    t = html.escape(text, quote=False)
    t = re.sub(r'`([^`]+)`', r'<span class="m">\1</span>', t)
    t = re.sub(r'\*\*([^*]+)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'==([^=]+)==', r'<span class="hl">\1</span>', t)
    t = re.sub(r'\(\(([^)]+)\)\)', r'<span class="y">\1</span>', t)
    return t


def plain(text):
    """Notes markup -> the words to read when a line has no say: of its own."""
    t = re.sub(r'\(\((.*?)\)\)', r', \1', text)
    t = re.sub(r'[*`=]', '', t).replace('→', ':')
    t = re.sub(r'\s+', ' ', t).strip()
    return t if re.search(r'[.!?]$', t) else t + '.'


def sentences(text):
    return [s for s in re.split(r'(?<=[.!?])\s+', text.strip()) if s]


def parse(path):
    doc = {'title': 'Read-along', 'sub': '', 'sections': []}
    sec = card = last = None
    n = 0
    for ln, raw in enumerate(open(path, encoding='utf-8'), 1):
        line = raw.rstrip('\n')
        if not line.strip():
            continue
        m = re.match(r'^\s*say:\s*(.+)$', line)
        if m:
            if last is None:
                sys.exit(f'{path}:{ln}: "say:" has nothing to belong to')
            last['say'] = (last.get('say', '') + ' ' + m.group(1).strip()).strip()
        elif line.startswith('### '):
            if sec is None:
                sys.exit(f'{path}:{ln}: a card (###) needs a section (##) above it')
            n += 1
            card = {'n': n, 'title': line[4:].strip(), 'items': [], 'say': ''}
            card['slug'] = f'{len(doc["sections"]):02d}-{len(sec["cards"]) + 1:02d}-{slug(card["title"])}'
            sec['cards'].append(card)
            last = card
        elif line.startswith('## '):
            m = re.match(r'^\[(.+?)\]\s*(.*)$', line[3:].strip())
            sec = {'chip': m.group(1) if m else str(len(doc['sections']) + 1), 'title': m.group(2) if m else line[3:].strip(), 'cards': []}
            doc['sections'].append(sec)
            card = last = None
        elif line.startswith('# '):
            doc['title'] = line[2:].strip()
        elif line.startswith('> '):
            doc['sub'] = (doc['sub'] + ' ' + line[2:].strip()).strip()
        elif line.startswith(('- ', '! ')):
            if card is None:
                sys.exit(f'{path}:{ln}: a line needs a card (###) above it')
            last = {'kind': 'trap' if line[0] == '!' else 'line', 'text': line[2:].strip()}
            card['items'].append(last)
        else:
            sys.exit(f'{path}:{ln}: cannot read this line: {line[:60]!r}')
    if not any(s['cards'] for s in doc['sections']):
        sys.exit(f'{path}: no cards found (a card starts with "### ")')
    return doc


def spoken(card):
    """[(key, sentence, starts_paragraph)] for one card. Keys: h = title, 1.. = lines."""
    out = []
    for key, text in [('h', card['say'])] + [(str(i), it.get('say') or plain(it['text'])) for i, it in enumerate(card['items'], 1)]:
        for j, s in enumerate(sentences(text) if text else []):
            out.append((key, s, j == 0))
    return out


def cards_of(doc):
    return [c for s in doc['sections'] for c in s['cards']]


# ----------------------------------------------------------------------------- audio

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def need(tool):
    if not shutil.which(tool):
        sys.exit(f'{tool} is not installed. Install ffmpeg (it ships {tool}) and try again.')


def duration(path):
    if path.lower().endswith('.wav'):
        with wave.open(path, 'rb') as w:
            return w.getnframes() / w.getframerate()
    need('ffprobe')
    return float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path]).stdout)


def silences(path):
    """[(start, end)] of pauses of 0.18 s or more."""
    if not shutil.which('ffmpeg'):
        return []
    err = run(['ffmpeg', '-v', 'info', '-i', path, '-af', 'silencedetect=noise=-38dB:d=0.18', '-f', 'null', '-']).stderr
    st = [float(x) for x in re.findall(r'silence_start: ([\d.]+)', err)]
    en = [float(x) for x in re.findall(r'silence_end: ([\d.]+)', err)]
    return list(zip(st, en))


ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'zero ten twenty thirty forty fifty sixty seventy eighty ninety'.split()


def number_words(tok):
    """'256' -> two hundred fifty six; '1.5' -> one point five. Rough, but enough for timing."""
    if '.' in tok:
        a, b = tok.split('.', 1)
        return number_words(a) + ['point'] + [ONES[int(d)] for d in b]
    n = int(tok)
    if n < 20:
        return [ONES[n]]
    if n < 100:
        return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
    if n < 1000:
        return [ONES[n // 100], 'hundred'] + (number_words(str(n % 100)) if n % 100 else [])
    if n < 1000000:
        return number_words(str(n // 1000)) + ['thousand'] + (number_words(str(n % 1000)) if n % 1000 else [])
    return [ONES[int(d)] for d in tok]


def tokens(sentence):
    out = []
    s = re.sub(r'(\d),(\d{3})', r'\1\2', sentence.replace('’', "'"))
    for tok in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?|\d+(?:\.\d+)?", s):
        if tok[0].isdigit():
            out += number_words(tok)
        elif tok.isupper() and 1 < len(tok) <= 5:
            out += list(tok.lower())                     # acronyms are read letter by letter
        else:
            out.append(tok.lower())
    return out


G2P = [('tion', 'SH AH N'), ('sion', 'ZH AH N'), ('igh', 'AY'), ('ch', 'CH'), ('sh', 'SH'), ('th', 'TH'), ('ph', 'F'), ('ck', 'K'),
       ('ng', 'NG'), ('qu', 'K W'), ('oo', 'UW'), ('ee', 'IY'), ('ea', 'IY'), ('ai', 'EY'), ('ay', 'EY'), ('ou', 'AW'), ('ow', 'OW'),
       ('oi', 'OY'), ('oy', 'OY'), ('au', 'AO'), ('aw', 'AO'), ('ie', 'IY'), ('a', 'AE'), ('b', 'B'), ('c', 'K'), ('d', 'D'),
       ('e', 'EH'), ('f', 'F'), ('g', 'G'), ('h', 'HH'), ('i', 'IH'), ('j', 'JH'), ('k', 'K'), ('l', 'L'), ('m', 'M'), ('n', 'N'),
       ('o', 'AA'), ('p', 'P'), ('q', 'K'), ('r', 'R'), ('s', 'S'), ('t', 'T'), ('u', 'AH'), ('v', 'V'), ('w', 'W'), ('x', 'K S'),
       ('y', 'IY'), ('z', 'Z')]


def guess_phones(word):
    """A rough spelling-to-sound guess for words the pronunciation dictionary lacks. Good enough to place a word in time."""
    w = re.sub(r"[^a-z]", '', word.lower())
    if len(w) > 3 and w.endswith('e') and w[-2] not in 'aeiou':
        w = w[:-1]                                       # silent final e
    out, i = [], 0
    while i < len(w):
        for g, p in G2P:
            if w.startswith(g, i):
                out.append(p)
                i += len(g)
                break
        else:
            i += 1
    return ' '.join(out) or 'AH'


def align(wav16, sents):
    """Start time of every sentence by forced alignment, or None if that is not possible."""
    try:
        from pocketsphinx import Decoder
    except ImportError:
        return None
    words, owner = [], []
    for i, s in enumerate(sents):
        for w in tokens(s):
            words.append(w)
            owner.append(i)
    if not words or any(i not in owner for i in range(len(sents))):
        return None
    dec = Decoder(samprate=16000, loglevel='ERROR', beam=1e-100, wbeam=1e-80, pbeam=1e-100)
    for w in sorted(set(words)):
        if dec.lookup_word(w) is None:
            dec.add_word(w, guess_phones(w), True)
    with wave.open(wav16, 'rb') as wf:
        pcm = wf.readframes(wf.getnframes())
    try:
        dec.set_align_text(' '.join(words))
        dec.start_utt()
        dec.process_raw(pcm, full_utt=True)
        dec.end_utt()
        segs = [(re.sub(r'\(\d+\)$', '', s.word), s.start_frame / 100.0, (s.end_frame + 1) / 100.0) for s in dec.seg()
                if not s.word.startswith('<') and s.word != '(NULL)']
    except Exception:
        return None
    if [w for w, _, _ in segs] != words:
        return None
    first = {}
    for k, o in enumerate(owner):
        first.setdefault(o, k)
    return [(round(segs[first[i]][1], 2), round(segs[max(k for k, o in enumerate(owner) if o == i)][2], 2)) for i in range(len(sents))]


def estimate(dur, sents, sil):
    """No aligner: share the time out by length, then move each boundary to the nearest pause."""
    total = sum(len(s) for s in sents)
    t, acc = [0.0], 0
    for s in sents[:-1]:
        acc += len(s)
        guess = dur * acc / total
        near = min(sil, key=lambda p: abs((p[0] + p[1]) / 2 - guess)) if sil else None
        t.append(round(near[1], 2) if near and abs((near[0] + near[1]) / 2 - guess) < 2.5 else round(guess, 2))
    return sorted(t)


def timings(path, sents, work):
    """(start times, method, boundaries that sit on a measured pause, boundaries)."""
    dur = duration(path)
    sil = silences(path)
    spans = None
    if shutil.which('ffmpeg'):
        wav16 = os.path.join(work, 'align.wav')
        run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-ac', '1', '-ar', '16000', wav16])
        if os.path.exists(wav16):
            spans = align(wav16, sents)
    if spans is None:
        return estimate(dur, sents, sil), 'estimated', None, len(sents) - 1
    ok = sum(1 for i in range(len(sents) - 1) if any(a < spans[i + 1][0] + 0.12 and b > spans[i][1] - 0.12 for a, b in sil))
    return [s for s, _ in spans], 'aligned', ok, len(sents) - 1


# ----------------------------------------------------------------------------- commands

def find_audio(folder, card):
    for ext in AUDIO_EXT:
        p = os.path.join(folder, card['slug'] + ext)
        if os.path.exists(p):
            return p
    return None


def cmd_script(a):
    doc = parse(a.notes)
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.notes)), 'narration')
    os.makedirs(out, exist_ok=True)
    for c in cards_of(doc):
        text = ' '.join(s for _, s, _ in spoken(c))
        open(os.path.join(out, c['slug'] + '.txt'), 'w', encoding='utf-8').write(text + '\n')
        print(f'{c["slug"]}.txt  {len(text)} characters')
    print(f'\nRecord or generate one audio file per card, named like the text file, and put them in an "audio" folder next to the notes.')


def cmd_tts(a):
    try:
        import soundfile
        from kokoro_onnx import Kokoro
    except ImportError:
        sys.exit('The tts command needs: pip install kokoro-onnx soundfile, plus the two Kokoro model files (see the README).')
    doc = parse(a.notes)
    out = a.audio or os.path.join(os.path.dirname(os.path.abspath(a.notes)), 'audio')
    os.makedirs(out, exist_ok=True)
    voice = Kokoro(a.model, a.voices)
    for c in cards_of(doc):
        text = ' '.join(s for _, s, _ in spoken(c))
        samples, rate = voice.create(text, voice=a.voice, speed=a.speed, lang='en-us')
        soundfile.write(os.path.join(out, c['slug'] + '.wav'), samples, rate)
        print(f'{c["slug"]}.wav  {len(samples) / rate:.1f} s')


def fmt(t):
    t = int(round(t))
    return f'{t // 60}:{t % 60:02d}'


def card_html(c, chip):
    k = f'c{c["n"]}'
    o = [f'<div class="c"><div class="h" data-k="{k}h"><span class="id">{html.escape(chip, quote=False)}</span><span class="t">{inline(c["title"])}</span></div>']
    lines = [(i, it) for i, it in enumerate(c['items'], 1)]
    if any(it['kind'] == 'line' for _, it in lines):
        o.append('<ul>' + ''.join(f'<li data-k="{k}-{i}">{inline(it["text"])}</li>' for i, it in lines if it['kind'] == 'line') + '</ul>')
    o += [f'<p class="x" data-k="{k}-{i}">✗ {inline(it["text"])}</p>' for i, it in lines if it['kind'] == 'trap']
    return '\n'.join(o) + '\n</div>'


def cmd_build(a):
    doc = parse(a.notes)
    base = os.path.dirname(os.path.abspath(a.notes))
    audio = a.audio or os.path.join(base, 'audio')
    out = a.out or os.path.join(base, 'site')
    os.makedirs(os.path.join(out, 'audio'), exist_ok=True)
    play, secs, sections, chips, n_text = [], [], [], [], 0
    for si, sec in enumerate(doc['sections']):
        color = PALETTE[si % len(PALETTE)]
        sid = f's{si + 1}'
        parts, pending, first, sec_audio = [], [], len(play), 0.0
        for c in sec['cards']:
            src = find_audio(audio, c)
            said = spoken(c)
            if not src or not said:
                n_text += 1
                pending.append(f'<div class="tcard">{card_html(c, sec["chip"])}</div>')
                continue
            if pending:
                parts.append('<div class="more"><p class="eyebrow">Text only</p><div class="grid">\n' + '\n'.join(pending) + '\n</div></div>')
                pending = []
            sents = [s for _, s, _ in said]
            if a.no_align:
                t, how, ok, nb = estimate(duration(src), sents, silences(src)), 'estimated', None, len(sents) - 1
            else:
                t, how, ok, nb = timings(src, sents, out)
            ext = os.path.splitext(src)[1].lower()
            dest = c['slug'] + ('.mp3' if shutil.which('ffmpeg') else ext)
            if shutil.which('ffmpeg') and ext != '.mp3':
                run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-ac', '1', '-codec:a', 'libmp3lame', '-b:a', '64k', os.path.join(out, 'audio', dest)])
            else:
                shutil.copyfile(src, os.path.join(out, 'audio', dest))
            dur = round(duration(os.path.join(out, 'audio', dest)), 2)
            cid = f'c{c["n"]}'
            label = f'{sec["chip"]} · {c["title"]}'
            keys = [f'{cid}h' if key == 'h' else f'{cid}-{key}' for key, _, _ in said]
            play.append({'id': cid, 'sec': si, 'src': f'audio/{dest}', 'dur': dur, 'lab': label, 's': [[t[i], keys[i]] for i in range(len(sents))]})
            paras, cur = [], None
            for i, (key, s, new) in enumerate(said):
                if new or cur is None:
                    cur = []
                    paras.append(cur)
                cur.append(f'<span class="{"s lab" if key == "h" else "s"}" data-i="{i}">{html.escape(s, quote=False)}</span>')
            parts.append(f'''<div class="blk" id="blk-{cid}">
<div class="bh2"><button class="pl sm" type="button" data-c="{len(play) - 1}" aria-label="Play {html.escape(label)}">▶</button><span class="bt">{html.escape(c["title"], quote=False)}</span><span class="len">{fmt(dur)}</span></div>
<div class="cols">
<div class="sheet">
{card_html(c, sec["chip"])}
</div>
<div class="said">
<h3>What is read</h3>
{chr(10).join("<p>" + " ".join(p) + "</p>" for p in paras)}
</div>
</div>
</div>''')
            sec_audio += dur
            note = '' if ok is None else f', {ok} of {nb} sentence breaks on a pause'
            print(f'{c["slug"]}: {len(sents)} sentences, {dur:.1f} s, {how}{note}')
            if os.path.exists(os.path.join(out, 'align.wav')):
                os.remove(os.path.join(out, 'align.wav'))
        if pending:
            parts.append('<div class="more"><p class="eyebrow">Text only</p><div class="grid">\n' + '\n'.join(pending) + '\n</div></div>')
        has = first < len(play)
        btn = f'<button class="pl" type="button" data-c="{first}" aria-label="Play {html.escape(sec["title"])}">▶</button>' if has else ''
        secs.append({'id': sid, 'lab': sec['chip'], 'k': color})
        sections.append(f'''<section class="dom" id="{sid}" style="--k:{color}" aria-labelledby="{sid}-t">
<div class="dh">{btn}<span class="id">{html.escape(sec["chip"], quote=False)}</span><h2 id="{sid}-t">{inline(sec["title"])}</h2><span class="len">{fmt(sec_audio)} of audio</span></div>
{chr(10).join(parts)}
</section>''')
        chips.append(f'<button class="dchip" type="button" data-s="{si}" style="--k:{color}" aria-label="{html.escape(sec["title"])}">{html.escape(sec["chip"], quote=False)}</button>')
    if not play:
        sys.exit(f'No audio found in {audio}. Run "python readalong.py script {a.notes}" to see the file names it expects.')
    total = sum(p['dur'] for p in play)
    facts = [f'{len(play)} cards read aloud', f'{int(total // 60)} min {int(round(total % 60))} s of audio'] + ([f'{n_text} text only'] if n_text else [])
    page = open(os.path.join(HERE, 'template.html'), encoding='utf-8').read()
    for key, val in {'__TITLE__': html.escape(doc['title'], quote=False), '__DESC__': html.escape(doc['sub'] or doc['title']),
                     '__SUB__': inline(doc['sub']), '__FACTS__': ''.join(f'<li>{f}</li>' for f in facts),
                     '__CHIPS__': '\n'.join(chips), '__SECTIONS__': '\n\n'.join(sections),
                     '__CLIPS__': json.dumps(play, separators=(',', ':')), '__SECS__': json.dumps(secs, separators=(',', ':')),
                     '__FIRSTDUR__': fmt(play[0]['dur']), '__FIRSTLAB__': html.escape(play[0]['lab'], quote=False),
                     '__FOOT__': 'Built with <a href="https://github.com/saleemsabeer/read-along" style="color:inherit">read-along</a>. Press space to play or pause, and the arrow keys to move one sentence.'}.items():
        page = page.replace(key, val)
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(page)
    print(f'\n{os.path.join(out, "index.html")}: {len(play)} cards with audio, {fmt(total)} in all. Serve the folder with any static web server.')


def main():
    ap = argparse.ArgumentParser(description='Turn notes and narration audio into a read-along page.')
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('script', help='write the narration text for each card')
    p.add_argument('notes'); p.add_argument('--out')
    p.set_defaults(fn=cmd_script)
    p = sub.add_parser('tts', help='make the narration with the Kokoro voice model (optional)')
    p.add_argument('notes'); p.add_argument('--audio'); p.add_argument('--voice', default='af_heart'); p.add_argument('--speed', type=float, default=1.0)
    p.add_argument('--model', default='kokoro-v1.0.onnx'); p.add_argument('--voices', default='voices-v1.0.bin')
    p.set_defaults(fn=cmd_tts)
    p = sub.add_parser('build', help='time the audio and build the page')
    p.add_argument('notes'); p.add_argument('--audio'); p.add_argument('--out'); p.add_argument('--no-align', action='store_true', help='skip forced alignment and estimate the timing')
    p.set_defaults(fn=cmd_build)
    a = ap.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
