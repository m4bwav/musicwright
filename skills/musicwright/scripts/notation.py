"""Notation for mw.py: read ABC, ASCII tab, MusicXML and MIDI; write MIDI, ABC, MusicXML and tab; a small synth.

Standard-library Python 3.9+. Times are in quarter-note beats; a tempo map turns them into seconds.
The readers cover what people paste and what models write (see musicwright-notation's
references/formats.md for the supported subset); anything outside it is reported as a warning,
never guessed silently.
"""
import math
import re
import struct
import wave
import zlib
import xml.etree.ElementTree as ET
import zipfile
from fractions import Fraction
from pathlib import Path


class NotationError(Exception):
    pass


# ---------------------------------------------------------------- model

class Note:
    __slots__ = ("start", "dur", "pitch", "vel", "tie", "glide", "slide_in", "vib")

    def __init__(self, start, dur, pitch, vel=90, tie=False):
        self.start, self.dur, self.pitch, self.vel, self.tie = float(start), float(dur), int(pitch), int(vel), tie
        self.glide = []  # slides held on one pluck: (beats after start, semitones from pitch)
        self.slide_in = 0  # slide into the first note from this many semitones away (tab /7 or a backslash)
        self.vib = False  # tab ~: vibrato asked for

    def bent(self):
        return bool(self.glide or self.slide_in or self.vib)

    def end(self):
        return self.start + self.dur


class Track:
    def __init__(self, name="", program=0, drums=False):
        self.name, self.program, self.drums, self.notes = name, program, drums, []


class Score:
    def __init__(self):
        self.title = ""
        self.tracks = []
        self.tempos = [(0.0, 120.0)]  # (beat, bpm)
        self.meter = (4, 4)
        self.key = None  # (fifths, "major"|"minor") when the source says
        self.warnings = []
        self.bar_issues = []  # ABC: {voice, bar, beats, expected} for each inner bar whose summed lengths miss the meter

    def notes(self):
        return [n for t in self.tracks for n in t.notes]

    def length_beats(self):
        return max((n.end() for n in self.notes()), default=0.0)

    def seconds(self, beat):
        """Beat -> seconds through the tempo map."""
        t, prev_b, prev_bpm = 0.0, 0.0, self.tempos[0][1]
        for b, bpm in self.tempos[1:]:
            if b >= beat:
                break
            t += (b - prev_b) * 60.0 / prev_bpm
            prev_b, prev_bpm = b, bpm
        return t + (beat - prev_b) * 60.0 / prev_bpm

    def summary(self):
        ns = self.notes()
        return {"title": self.title, "tracks": [{"name": t.name, "program": t.program, "drums": t.drums, "notes": len(t.notes),
                                                 "range": [midi_name(min(n.pitch for n in t.notes)), midi_name(max(n.pitch for n in t.notes))] if t.notes else None}
                                                for t in self.tracks],
                "notes": len(ns), "beats": round(self.length_beats(), 3), "duration_s": round(self.seconds(self.length_beats()), 3),
                "bpm": self.tempos[0][1], "tempo_changes": len(self.tempos) - 1, "meter": f"{self.meter[0]}/{self.meter[1]}",
                "key": key_name(*self.key) if self.key else None}


NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NAMES_FLAT = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
LETTER_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
MAJOR_FIFTHS = {"C": 0, "G": 1, "D": 2, "A": 3, "E": 4, "B": 5, "F#": 6, "C#": 7, "F": -1, "Bb": -2, "Eb": -3,
                "Ab": -4, "Db": -5, "Gb": -6, "Cb": -7}
MODE_SHIFT = {"": 0, "maj": 0, "major": 0, "ion": 0, "m": -3, "min": -3, "minor": -3, "aeo": -3, "dor": -2,
              "phr": -4, "lyd": 1, "mix": -1, "loc": -5}
SHARP_ORDER, FLAT_ORDER = "FCGDAEB", "BEADGCF"


def midi_name(p):
    return f"{NAMES_SHARP[p % 12]}{p // 12 - 1}"


def parse_pitch_name(s):
    """'E2', 'F#3', 'Bb1' -> MIDI number."""
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d)", s.strip())
    if not m:
        raise NotationError(f"cannot read pitch {s!r} (write it like E2, F#3 or Bb1)")
    pc = LETTER_PC[m.group(1).upper()] + {"#": 1, "b": -1, "": 0}[m.group(2)]
    return 12 * (int(m.group(3)) + 1) + pc


def key_name(fifths, mode):
    order = ["Cb", "Gb", "Db", "Ab", "Eb", "Bb", "F", "C", "G", "D", "A", "E", "B", "F#", "C#"]
    if mode == "minor":
        minors = ["Ab", "Eb", "Bb", "F", "C", "G", "D", "A", "E", "B", "F#", "C#", "G#", "D#", "A#"]
        return minors[fifths + 7] + " minor"
    return order[fifths + 7] + " major"


def key_signature(fifths):
    """letter -> alteration for a key signature."""
    sig = {c: 0 for c in "ABCDEFG"}
    for c in (SHARP_ORDER[:fifths] if fifths > 0 else FLAT_ORDER[:-fifths]):
        sig[c] = 1 if fifths > 0 else -1
    return sig


KS_MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
KS_MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def estimate_key(notes):
    """Krumhansl-Schmuckler on duration-weighted pitch classes -> (fifths, mode)."""
    hist = [0.0] * 12
    for n in notes:
        hist[n.pitch % 12] += n.dur
    if not any(hist):
        return (0, "major")

    def corr(a, b):
        ma, mb = sum(a) / 12, sum(b) / 12
        num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
        den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) or 1
        return num / den
    best = max(((corr([prof[(i - k) % 12] for i in range(12)], hist), k, mode)
                for mode, prof in (("major", KS_MAJ), ("minor", KS_MIN)) for k in range(12)))
    _, tonic, mode = best
    rel = tonic if mode == "major" else (tonic + 3) % 12
    fifths = (rel * 7) % 12
    if fifths > 6:
        fifths -= 12
    return (fifths, mode)


GM = {"piano": 0, "bright piano": 1, "electric piano": 4, "harpsichord": 6, "celesta": 8, "glockenspiel": 9,
      "music box": 10, "vibraphone": 11, "marimba": 12, "xylophone": 13, "organ": 19, "church organ": 19,
      "accordion": 21, "harmonica": 22, "nylon guitar": 24, "guitar": 25, "steel guitar": 25, "jazz guitar": 26,
      "clean guitar": 27, "muted guitar": 28, "overdrive guitar": 29, "distortion guitar": 30, "bass": 33,
      "acoustic bass": 32, "fingered bass": 33, "picked bass": 34, "fretless bass": 35, "slap bass": 36,
      "violin": 40, "viola": 41, "cello": 42, "contrabass": 43, "harp": 46, "timpani": 47, "strings": 48,
      "choir": 52, "trumpet": 56, "trombone": 57, "tuba": 58, "french horn": 60, "horn": 60, "brass": 61,
      "soprano sax": 64, "alto sax": 65, "sax": 65, "tenor sax": 66, "baritone sax": 67, "oboe": 68,
      "english horn": 69, "bassoon": 70, "clarinet": 71, "piccolo": 72, "flute": 73, "recorder": 74,
      "pan flute": 75, "shakuhachi": 77, "whistle": 78, "ocarina": 79, "synth lead": 80, "synth pad": 88,
      "sitar": 104, "banjo": 105, "shamisen": 106, "koto": 107, "kalimba": 108, "bagpipe": 109, "fiddle": 110,
      "steel drums": 114}


def program_of(spec):
    if spec is None:
        return None
    s = str(spec).strip().lower()
    if s.isdigit():
        v = int(s)
        if not 0 <= v <= 127:
            raise NotationError("--program numbers run 0-127 (General MIDI, zero-based: 73 is flute)")
        return v
    if s not in GM:
        raise NotationError(f"unknown instrument {spec!r}; use a General MIDI number 0-127 or one of: {', '.join(sorted(GM))}")
    return GM[s]


# ---------------------------------------------------------------- bars and repeats (shared by ABC and MusicXML)

class Bar:
    def __init__(self):
        self.events = []  # (offset_beats, Note) with Note.start relative to the bar
        self.length = 0.0
        self.start_repeat = self.end_repeat = False
        self.ending = None  # set of pass numbers
        self.chords = []  # (offset, symbol)
        self.ending_closed = False


def expand_bars(bars):
    """Play repeats and first/second endings; returns bars in performance order."""
    out, i, start, pas, done, last_end = [], 0, 0, 1, set(), -1
    guard = 0
    while i < len(bars):
        guard += 1
        if guard > 100000:
            break
        b = bars[i]
        if b.start_repeat and pas == 1:
            start = i
        if pas == 2 and not b.ending and i > last_end:
            pas = 1
        if b.ending and pas not in b.ending:
            i += 1
            continue
        out.append(b)
        if b.end_repeat and i not in done:
            done.add(i)
            last_end = i
            i, pas = start, 2
            continue
        if b.end_repeat:
            pas, start = 1, i + 1
        i += 1
    return out


def bars_to_notes(bars, track):
    t = 0.0
    chords = []
    for b in bars:
        for off, n in b.events:
            track.notes.append(Note(t + off, n.dur, n.pitch, n.vel, n.tie))
        for off, sym in b.chords:
            chords.append((t + off, sym))
        t += b.length
    merge_ties(track)
    return t, chords


def merge_ties(track):
    notes = sorted(track.notes, key=lambda n: (n.start, n.pitch))
    out, open_ties = [], {}
    for n in notes:
        key = n.pitch
        prev = open_ties.get(key)
        if prev is not None and abs(prev.end() - n.start) < 1e-6:
            prev.dur += n.dur
            prev.tie = n.tie
            if not n.tie:
                del open_ties[key]
            continue
        out.append(n)
        if n.tie:
            open_ties[key] = n
        else:
            open_ties.pop(key, None)
    for n in out:
        n.tie = False
    track.notes = out


# ---------------------------------------------------------------- chord symbols

CHORD_INTERVALS = [("maj7", [0, 4, 7, 11]), ("m7b5", [0, 3, 6, 10]), ("dim7", [0, 3, 6, 9]), ("m7", [0, 3, 7, 10]),
                   ("mmaj7", [0, 3, 7, 11]), ("7sus4", [0, 5, 7, 10]), ("sus4", [0, 5, 7]), ("sus2", [0, 2, 7]),
                   ("dim", [0, 3, 6]), ("aug", [0, 4, 8]), ("+", [0, 4, 8]), ("m6", [0, 3, 7, 9]), ("6", [0, 4, 7, 9]),
                   ("9", [0, 4, 7, 10, 14]), ("add9", [0, 4, 7, 14]), ("m9", [0, 3, 7, 10, 14]), ("7", [0, 4, 7, 10]),
                   ("min", [0, 3, 7]), ("maj", [0, 4, 7]), ("m", [0, 3, 7]), ("5", [0, 7]), ("", [0, 4, 7])]


def chord_pitches(sym):
    m = re.fullmatch(r"([A-G])([#b]?)([^/]*)(?:/([A-G][#b]?))?", sym.strip())
    if not m:
        return None
    root = LETTER_PC[m.group(1)] + {"#": 1, "b": -1, "": 0}[m.group(2)]
    qual = m.group(3)
    for name, iv in CHORD_INTERVALS:
        if qual == name:
            break
    else:
        return None
    base = 48 + root if root <= 6 else 36 + root  # root between F#2 and F#3
    ps = [base + i for i in iv]
    if m.group(4):
        b = LETTER_PC[m.group(4)[0]] + {"#": 1, "b": -1, "": 0}[m.group(4)[1:] or ""]
        ps = [36 + b] + ps
    return ps


def chord_parts(sym):
    """(root pitch class, quality, interval list, slash-bass pitch class or None), or None when not understood."""
    m = re.fullmatch(r"([A-G])([#b]?)([^/]*)(?:/([A-G][#b]?))?", sym.strip())
    if not m:
        return None
    root = (LETTER_PC[m.group(1)] + {"#": 1, "b": -1, "": 0}[m.group(2)]) % 12
    iv = dict(CHORD_INTERVALS).get(m.group(3))
    if iv is None:
        return None
    bass = None
    if m.group(4):
        bass = (LETTER_PC[m.group(4)[0]] + {"#": 1, "b": -1, "": 0}[m.group(4)[1:] or ""]) % 12
    return root, m.group(3), iv, bass


def voice_motion(a, b):
    """Semitones moved from voicing a to voicing b: sorted voices paired when the counts match, else each note of the
    larger chord to the nearest note of the smaller one."""
    a, b = sorted(a), sorted(b)
    if len(a) == len(b):
        return sum(abs(x - y) for x, y in zip(a, b))
    big, small = (a, b) if len(a) > len(b) else (b, a)
    return sum(min(abs(x - y) for y in small) for x in big)


def _voicings(root, iv, lo=40, hi=67):
    """Every close-position inversion of a chord with its lowest note in [lo, lo + 12) and its top at most hi."""
    pcs = []
    for i in iv:
        if (root + i) % 12 not in pcs:
            pcs.append((root + i) % 12)
    out = []
    for k in range(len(pcs)):
        rot = pcs[k:] + pcs[:k]
        first = lo + (rot[0] - lo) % 12
        v = [first]
        for pc in rot[1:]:
            v.append(v[-1] + (pc - v[-1]) % 12)
        if v[-1] <= hi:
            out.append(v)
    return out


def voice_lead(chords, root_position=False):
    """Pitches for each chord symbol (None when not understood). The first chord, and every chord with root_position,
    is chord_pitches' root position; later chords take the close inversion that moves least from the previous voicing
    (after Surmani and Manus, Alfred's Essentials of Music Theory, Book 3: shared notes held, IV in second inversion
    and V in first). Ties go to the voicing nearest the middle of the register. Slash chords keep their named bass."""
    out, prev = [], None
    for sym in chords:
        ps, parts = chord_pitches(sym), chord_parts(sym)
        if ps is None or parts is None:
            out.append(None)
            continue
        root, _, iv, bass = parts
        upper = ps[1:] if bass is not None else ps
        if prev is not None and not root_position:
            cands = _voicings(root, iv) or [upper]
            upper = min(cands, key=lambda v: (voice_motion(prev, v), abs(sum(v) / len(v) - 54)))
        prev = upper
        out.append(([36 + bass] if bass is not None else []) + upper)
    return out


def add_chord_track(score, chords, end_beat, program=0, root_position=False):
    if not chords:
        return 0
    t = Track("chords", program)
    bad = []
    voiced = voice_lead([sym for _, sym in chords], root_position)
    for i, (beat, sym) in enumerate(chords):
        nxt = chords[i + 1][0] if i + 1 < len(chords) else end_beat
        ps = voiced[i]
        if ps is None:
            bad.append(sym)
            continue
        for p in ps:
            t.notes.append(Note(beat, max(nxt - beat, 0.25), p, 64))
    if bad:
        score.warnings.append(f"chord symbols not understood (skipped): {', '.join(sorted(set(bad)))}")
    if t.notes:
        score.tracks.append(t)
    return len(chords) - len(bad)


# ---------------------------------------------------------------- ABC

# ---------------------------------------------------------------- compact score text (.mws)

MWS_KEY = re.compile(r"(?i)^(title|bpm|meter|program|chords|melody|part)\b\s*([^:]*):\s*(.*)$")
MWS_TOKEN = re.compile(r"^(>?)([^:]+?)(?::(\d+(?:\.\d+)?|\d+/\d+))?$")
MWS_SNIFF = re.compile(r"(?mi)^(melody|chords|part\b[^:\n]*)\s*:")
MWS_STEPS = re.compile(r"^([xX.]+)(?::(\d+(?:\.\d+)?|\d+/\d+))?(?:\*(\d+))?$")
# Part presets: a part named after one gets its sound without a program number.
# Drums take step patterns (x hit, X accent, . rest; default step half a beat; *N repeats).
MWS_DRUMS = {"kick": (36, 100), "snare": (38, 95), "brush": (38, 50), "rim": (37, 80), "clap": (39, 90),
             "hat": (42, 70), "openhat": (46, 70), "shaker": (82, 60), "ride": (51, 70), "tom": (45, 85)}
MWS_PITCHED = {"pad": 89, "lead": 81, "bass": 33, "keys": 4, "piano": 0, "strings": 48, "harp": 46,
               "bells": 14, "flute": 73, "pluck": 25, "organ": 16}
ARRANGE_DRUMS = {"kick": "x...x...", "snare": "..x...x.", "brush": "..X.x.X.", "rim": "..x...x.", "clap": "..x...x.",
                 "hat": "xxxxxxxx", "openhat": ".x.x.x.x", "shaker": "XxxxXxxx", "ride": "x.xxx.xx", "tom": "......xx"}


def _mws_beats(txt, line_no):
    if txt is None:
        return None
    try:
        v = float(Fraction(txt))
    except (ValueError, ZeroDivisionError):
        raise NotationError(f"line {line_no}: cannot read length {txt!r}")
    if v <= 0:
        raise NotationError(f"line {line_no}: a length must be above 0, got {txt!r}")
    return v


def parse_mws(text):
    """Compact score text an agent can write in one go (musicwright score, .mws).

    title: Night road        bpm: 96        meter: 4/4        program: 0
    chords: Am7/G:4 F:2 G:2               symbol:beats, slash bass, default one bar
    melody: C4+E4:2 >G4:1 -:1             pitch:beats, + stacks, > slides in from the last note, - rests
    part bass 33: A2:2 G2:2               a named part with its General MIDI program
    part kick: x...x...*2                 a preset part (MWS_DRUMS, MWS_PITCHED) needs no program

    A token without :beats keeps the previous length (1 at the start). Lines of one part join up.
    """
    score = Score()
    parts, order, chords = {}, [], []
    num, den = 4, 4
    default_prog = 0
    for line_no, raw in enumerate(text.splitlines(), 1):
        line = re.split(r"(?:^|\s)#", raw, maxsplit=1)[0].strip()  # a comment starts a word; the # of F#4 does not
        if not line:
            continue
        m = MWS_KEY.match(line)
        if not m:
            raise NotationError(f"line {line_no}: expected 'title:', 'bpm:', 'meter:', 'program:', 'chords:', "
                                f"'melody:' or 'part NAME PROGRAM:', got {line[:40]!r}")
        key, arg, val = m.group(1).lower(), m.group(2).split(), m.group(3).strip()
        if key == "title":
            score.title = val
        elif key == "bpm":
            score.tempos = [(0.0, float(_mws_beats(val, line_no)))]
        elif key == "meter":
            mm = re.fullmatch(r"(\d+)\s*/\s*(\d+)", val)
            if not mm:
                raise NotationError(f"line {line_no}: write the meter like 4/4 or 6/8")
            num, den = int(mm.group(1)), int(mm.group(2))
            score.meter = (num, den)
        elif key == "program":
            default_prog = program_of(val)
        elif key == "chords":
            for tok in val.split():
                tm = MWS_TOKEN.match(tok)
                sym = tm.group(2) if tm else tok
                if chord_pitches(sym) is None:
                    raise NotationError(f"line {line_no}: chord symbol {sym!r} not understood (e.g. Am7, F#m, Bb/D, Am7/G)")
                chords.append((sym, _mws_beats(tm.group(3), line_no) if tm else None))
        else:
            if key == "melody":
                name, prog = "melody", None
            else:
                if not arg:
                    raise NotationError(f"line {line_no}: name the part, e.g. 'part bass 33: A2:2'")
                name, prog = arg[0], (program_of(arg[1]) if len(arg) > 1 else None)
            if name not in parts:
                parts[name] = {"prog": prog, "toks": []}
                order.append(name)
            elif prog is not None:
                parts[name]["prog"] = prog
            parts[name]["toks"] += [(t, line_no) for t in val.split()]
    bar = num * 4.0 / den
    for name in order:
        pr = parts[name]
        base = name.lower().rstrip("0123456789")
        drum = MWS_DRUMS.get(base) if pr["prog"] is None else None
        prog = pr["prog"] if pr["prog"] is not None else MWS_PITCHED.get(base, default_prog)
        t = Track(name, prog, drums=bool(drum))
        beat, length, prev = 0.0, 1.0, None
        if drum:
            for tok, line_no in pr["toks"]:
                dm = MWS_STEPS.match(tok)
                rm = MWS_TOKEN.match(tok)
                if not dm and rm and rm.group(2) == "-":
                    beat += _mws_beats(rm.group(3), line_no) or 0.5
                    continue
                if not dm:
                    raise NotationError(f"line {line_no}: drum part {name} takes steps like x..x or X.x.:1/4*2, got {tok!r}")
                step = _mws_beats(dm.group(2), line_no) or 0.5
                for _ in range(int(dm.group(3) or 1)):
                    for ch in dm.group(1):
                        if ch != ".":
                            t.notes.append(Note(beat, step, drum[0], min(127, drum[1] + (25 if ch == "X" else 0))))
                        beat += step
            score.tracks.append(t)
            continue
        for tok, line_no in pr["toks"]:
            tm = MWS_TOKEN.match(tok)
            if not tm:
                raise NotationError(f"line {line_no}: cannot read {tok!r} (write C4:1, C4+E4:2, >G4 or -:1)")
            length = _mws_beats(tm.group(3), line_no) or length
            body = tm.group(2)
            if body == "-":
                beat += length
                continue
            ps = [parse_pitch_name(x) for x in body.split("+")]
            top = max(ps)
            for p in ps:
                n = Note(beat, length, p)
                if tm.group(1):
                    if prev is None:
                        score.warnings.append(f"line {line_no}: '>' on the first note of {name} has nothing to slide from")
                    else:
                        n.slide_in = max(-12, min(12, prev - top))
                t.notes.append(n)
            prev = top
            beat += length
        score.tracks.append(t)
    if chords:
        beat, ch = 0.0, []
        for sym, ln in chords:
            ch.append((beat, sym))
            beat += ln or bar
        score._chords = ch
        score._chords_end = beat
    if not score.tracks and not chords:
        raise NotationError("no melody, part or chords line found")
    return score


def _pname(p):
    return ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"][p % 12] + str(p // 12 - 1)


def arrange_mws(parts, chords, bars=4, bpm=96, meter=(4, 4), title=""):
    """Short part list + chord list -> .mws text, one bar per chord, cycled to fill the bars.

    Drums get a stock one-bar pattern (cut or doubled to the meter); pad, strings and organ hold the chord,
    keys, piano, harp and pluck strike it on each beat, bass plays roots, lead walks chord tones,
    the other pitched presets hold the top note. A first draft to edit, not an arrangement.
    """
    num, den = meter
    beats = num * 4.0 / den
    steps = int(round(beats * 2))
    seq = [chords[i % len(chords)] for i in range(bars)] if chords else []
    for c in seq:
        if chord_pitches(c) is None:
            raise NotationError(f"chord symbol {c!r} not understood (e.g. Am7, F#m, Bb/D)")
    b = f"{beats:g}"
    whole, rest = int(beats), beats - int(beats)
    tail = [f"-:{rest:g}"] if rest else []
    lines = ([f"title: {title}"] if title else []) + [f"bpm: {bpm:g}", f"meter: {num}/{den}"]
    if seq:  # the chords line plays; with a harmony part it stays as a comment so the chord is not doubled
        held = any(p.strip().lower() in ("pad", "strings", "organ", "keys", "piano", "harp", "pluck") for p in parts)
        lines.append(("# " if held else "") + "chords: " + " ".join(f"{c}:{b}" for c in seq))
    for raw in parts:
        name = raw.strip().lower()
        if not name:
            continue
        if name in ARRANGE_DRUMS:
            pat = (ARRANGE_DRUMS[name] * 2)[:steps]
            lines.append(f"part {name}: {pat}*{bars}")
            continue
        if name not in MWS_PITCHED:
            raise NotationError(f"no preset called {name!r}: drums {', '.join(ARRANGE_DRUMS)}; pitched {', '.join(MWS_PITCHED)}")
        if not seq:
            raise NotationError(f"{name} needs chords to follow")
        toks = []
        for c in seq:
            ps = chord_pitches(c)
            root = ps[1] if "/" in c else ps[0]
            top3 = "+".join(_pname(x + 12) for x in ps[-3:])
            if name == "bass":
                toks.append(f"{_pname(root % 12 + 36)}:{b}")
            elif name in ("pad", "strings", "organ"):
                toks.append(f"{top3}:{b}")
            elif name in ("keys", "piano", "harp", "pluck"):
                toks += [f"{top3}:1"] * whole + tail
            elif name == "lead":
                walk = [ps[-3] + 24, ps[-2] + 24, ps[-1] + 24, ps[-2] + 24]
                toks += [f"{_pname(walk[i % 4])}:1" for i in range(whole)] + tail
            else:
                toks.append(f"{_pname(ps[-1] + 24)}:{b}")
        lines.append(f"part {name}: " + " ".join(toks))
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- ABC

ABC_TUPLET_Q = {2: 3, 3: 2, 4: 3, 5: 2, 6: 2, 7: 2, 8: 3, 9: 2}
ABC_NOTE = re.compile(r"(\^\^|\^|__|_|=)?([A-Ga-g])([,']*)(\d*)(/*)(\d*)")
ABC_REST = re.compile(r"([zx])(\d*)(/*)(\d*)")


def abc_length(num, slashes, den, unit):
    n = Fraction(int(num)) if num else Fraction(1)
    if slashes:
        d = int(den) if den else 2 ** len(slashes)
        n /= d
    return n * unit


def abc_key(text):
    t = text.strip()
    if not t or t.lower().startswith("none"):
        return 0, "major"
    if t.upper().startswith("HP") or t.lower().startswith("hp"):
        return 2, "major"
    m = re.match(r"([A-G])([#b]?)\s*([A-Za-z]*)", t)
    if not m:
        return 0, "major"
    tonic = m.group(1) + m.group(2)
    mode = m.group(3).lower()[:3] if m.group(3).lower() not in ("m", "min", "minor", "major", "maj") else m.group(3).lower()
    if mode in ("exp", "cle", "tra", "oct", "mid", "sta", "met"):
        mode = ""
    shift = MODE_SHIFT.get(mode, MODE_SHIFT.get(mode[:3], 0))
    base = MAJOR_FIFTHS.get(tonic)
    if base is None:  # enharmonic tonics such as A# or D#
        base = MAJOR_FIFTHS.get(NAMES_FLAT[(LETTER_PC[tonic[0]] + (1 if tonic[1:] == "#" else -1)) % 12], 0)
    f = base + shift
    while f > 7:
        f -= 12
    while f < -7:
        f += 12
    return f, ("minor" if shift == -3 else "major")


def parse_abc(text, select=None):
    """ABC 2.1 subset -> Score. select picks one tune by X: number (default the first)."""
    tunes = re.split(r"(?m)^(?=X:)", text)
    tunes = [t for t in tunes if t.strip().startswith("X:")] or [text]
    if select is not None:
        tunes = [t for t in tunes if re.match(rf"X:\s*{select}\b", t.strip())] or tunes
    tune = tunes[0]
    score = Score()
    unit = None
    meter = (4, 4)
    fifths, mode = 0, "major"
    bpm = None
    voices = {}  # id -> state
    order = []
    programs = {}
    cur_id = "1"
    in_body = False

    def voice(vid):
        if vid not in voices:
            voices[vid] = {"bars": [Bar()], "t": 0.0, "acc": {}, "tie_next": False, "tuplet": None, "broken": None,
                           "last": None, "name": vid, "fifths": fifths}
            order.append(vid)
        return voices[vid]

    def apply_field(k, v, header):
        nonlocal unit, meter, fifths, mode, bpm, cur_id
        v = v.split("%")[0].strip()
        if k == "T" and not score.title:
            score.title = v
        elif k == "L":
            m = re.match(r"(\d+)/(\d+)", v)
            if m:
                unit = Fraction(int(m.group(1)), int(m.group(2))) * 4
        elif k == "M":
            if v in ("C", ""):
                meter = (4, 4)
            elif v == "C|":
                meter = (2, 2)
            else:
                m = re.match(r"(\d+)/(\d+)", v)
                if m:
                    meter = (int(m.group(1)), int(m.group(2)))
            if header:
                score.meter = meter
        elif k == "K":
            fifths, mode = abc_key(v)
            if score.key is None:
                score.key = (fifths, mode)
            for st in voices.values():
                st["fifths"] = fifths
            return True
        elif k == "Q":
            m = re.search(r"(\d+)/(\d+)\s*=\s*(\d+(?:\.\d+)?)", v)
            if m:
                beat = Fraction(int(m.group(1)), int(m.group(2))) * 4
                bpm = float(m.group(3)) * float(beat)
            else:
                m = re.search(r"(\d+(?:\.\d+)?)", v)
                if m:
                    bpm = float(m.group(1)) * float(unit or Fraction(1, 2))
        elif k == "V":
            vid = v.split()[0] if v else "1"
            st = voice(vid)
            nm = re.search(r'(?:name|nm)\s*=\s*"([^"]*)"', v)
            if nm:
                st["name"] = nm.group(1)
            cur_id = vid
        return False

    lines = tune.splitlines()
    for raw in lines:
        line = raw.rstrip()
        if line.startswith("%%MIDI"):
            m = re.match(r"%%MIDI\s+program\s+(?:(\d+)\s+)?(\d+)", line)
            if m:
                programs[cur_id] = int(m.group(2))
            continue
        if line.startswith("%") or not line.strip():
            continue
        fm = re.match(r"^([A-Za-z]):(.*)$", line)
        if fm and not (in_body and fm.group(1) in "|"):
            k, v = fm.group(1), fm.group(2)
            if apply_field(k, v, not in_body) and not in_body:
                in_body = True
                if unit is None:
                    unit = Fraction(1, 16) * 4 if meter[0] / meter[1] < 0.75 else Fraction(1, 8) * 4
            continue
        if not in_body:
            continue
        if unit is None:
            unit = Fraction(1, 2)
        parse_abc_line(line, voice(cur_id), unit, lambda: meter, score, apply_field)

    if bpm is None:
        bpm = 120.0
        score.warnings.append("no Q: tempo; rendered at 120 quarter notes a minute (set Q:1/4=N or --bpm)")
    score.tempos = [(0.0, bpm)]
    all_chords = []
    for vid in order:
        st = voices[vid]
        bars = [b for b in st["bars"] if b.events or b.length or b.chords or b.end_repeat or b.start_repeat]
        expected = 4.0 * score.meter[0] / score.meter[1]
        for i, b in enumerate(bars[1:-1], 2):  # first and last bars may be pickups
            if abs(b.length - expected) > 1e-6:
                score.warnings.append(f"voice {st['name']} bar {i} lasts {b.length:g} beats, not {expected:g}")
                score.bar_issues.append({"voice": st["name"], "bar": i, "beats": round(b.length, 4), "expected": expected})
        tr = Track(st["name"], programs.get(vid, 0))
        end, chords = bars_to_notes(expand_bars(bars), tr)
        all_chords.extend(chords)
        score.tracks.append(tr)
    score._chords = all_chords
    if not score.notes():
        raise NotationError("no notes found; is this ABC (an X: line, a K: line, then the tune)?")
    return score


def parse_abc_line(line, st, unit, meter_fn, score, apply_field):
    i, n = 0, len(line)
    chord = None  # list of Notes being collected inside [ ]
    pending_ending = None

    def bar():
        return st["bars"][-1]

    def new_bar(end_repeat=False, start_repeat=False):
        b = bar()
        b.length = st["t"]
        if end_repeat:
            b.end_repeat = True
        nb = Bar()
        nb.start_repeat = start_repeat
        if b.ending and not end_repeat and not b.ending_closed:
            nb.ending = b.ending
        st["bars"].append(nb)
        st["t"] = 0.0
        st["acc"] = {}

    def add_note(pitch, length, tie):
        f = 1.0
        if st["tuplet"]:
            p, q, left = st["tuplet"]
            f = q / p
            st["tuplet"] = (p, q, left - 1) if left > 1 else None
        if st["broken"] is not None:
            f *= st["broken"]
            st["broken"] = None
        dur = float(length) * f
        note = Note(st["t"], dur, pitch, 90, tie)
        return note

    while i < n:
        c = line[i]
        if c == "%":
            break
        if c == "\\" or c in " \t`y":
            i += 1
            continue
        if c == '"':
            j = line.find('"', i + 1)
            j = n if j < 0 else j
            sym = line[i + 1:j]
            if sym and sym[0] not in "^_<>@":
                bar().chords.append((st["t"], sym))
            i = j + 1
            continue
        if c in "!+":
            j = line.find(c, i + 1)
            i = n if j < 0 else j + 1
            continue
        if c == "[" and i + 2 < n and line[i + 1].isalpha() and line[i + 2] == ":":
            j = line.find("]", i)
            j = n if j < 0 else j
            apply_field(line[i + 1], line[i + 3:j], False)
            if line[i + 1] == "K":
                st["acc"] = {}
            i = j + 1
            continue
        if c == "[" and i + 1 < n and line[i + 1].isdigit():
            m = re.match(r"\[([\d,\-]+)", line[i:])
            bar().ending = parse_ending(m.group(1))
            i += len(m.group(0))
            continue
        if c in "|:":
            m = re.match(r"(:*)(\|\]|\|\||\[\||\|)?(:*)(\d[\d,\-]*)?", line[i:])
            tok = m.group(0)
            if not tok:
                i += 1
                continue
            ends, bl, starts, ending = m.group(1), m.group(2), m.group(3), m.group(4)
            if not bl and ends and starts:  # "::"
                ends, starts = ":", ":"
            if chord is not None:
                chord = None
            closing = bool(ends) or bl in ("||", "|]", "[|") or bool(starts)
            if bar().ending is not None and closing:
                bar().ending_closed = True
            if st["t"] > 0 or bar().events or ends:
                new_bar(end_repeat=bool(ends), start_repeat=bool(starts))
            elif starts:
                bar().start_repeat = True
            if ending:
                bar().ending = parse_ending(ending)
            i += len(tok)
            continue
        if c == "[":
            chord = []
            i += 1
            continue
        if c == "]" and chord is not None:
            m = re.match(r"\](\d*)(/*)(\d*)", line[i:])
            mult = abc_length(m.group(1), m.group(2), m.group(3), Fraction(1)) if (m.group(1) or m.group(2)) else Fraction(1)
            tie = False
            j = i + len(m.group(0))
            if j < n and line[j] == "-":
                tie = True
                j += 1
            if chord:
                first = chord[0].dur * float(mult)
                for note in chord:
                    note.dur *= float(mult)
                    note.tie = note.tie or tie
                    bar().events.append((note.start, note))
                st["last"] = chord
                st["t"] += first
            chord = None
            i = j
            continue
        if c == "(" and i + 1 < n and line[i + 1].isdigit():
            m = re.match(r"\((\d)(?::(\d*))?(?::(\d*))?", line[i:])
            p = int(m.group(1))
            q = int(m.group(2)) if m.group(2) else ABC_TUPLET_Q.get(p, 2)
            if p in (5, 7, 9) and not m.group(2) and meter_fn()[1] == 8 and meter_fn()[0] % 3 == 0:
                q = 3
            r = int(m.group(3)) if m.group(3) else p
            st["tuplet"] = (p, q, r)
            i += len(m.group(0))
            continue
        if c in "()":
            i += 1
            continue
        if c in "><":
            m = re.match(r"(>+|<+)", line[i:])
            k = len(m.group(1))
            long_f, short_f = 2 - 0.5 ** k, 0.5 ** k
            prev = st["last"]
            if prev:
                fa, fb = (long_f, short_f) if c == ">" else (short_f, long_f)
                add = None
                for note in prev:
                    old = note.dur
                    note.dur *= fa
                    add = note.dur - old
                st["t"] += add or 0
                st["broken"] = fb
            i += k
            continue
        if c == "-":
            if st["last"]:
                for note in st["last"]:
                    note.tie = True
            i += 1
            continue
        if c in ".~HLMOPSTuvJR":
            i += 1
            continue
        if c == "Z":
            m = re.match(r"Z(\d*)", line[i:])
            k = int(m.group(1) or 1)
            full = 4.0 * meter_fn()[0] / meter_fn()[1]
            for b in range(k):
                st["t"] += full
                if b < k - 1:
                    new_bar()
            i += len(m.group(0))
            continue
        m = ABC_REST.match(line, i)
        if m:
            length = abc_length(m.group(2), m.group(3), m.group(4), unit)
            note = add_note(0, length, False)
            st["t"] += note.dur
            st["last"] = None
            i = m.end()
            continue
        m = ABC_NOTE.match(line, i)
        if m:
            acc, letter, octs, num, slashes, den = m.groups()
            up = letter.upper()
            octave = 5 if letter.islower() else 4
            octave += octs.count("'") - octs.count(",")
            keyacc = key_signature(st["fifths"])[up]
            akey = (up, octave)
            if acc:
                alter = {"^": 1, "^^": 2, "_": -1, "__": -2, "=": 0}[acc]
                st["acc"][akey] = alter
            else:
                alter = st["acc"].get(akey, keyacc)
            pitch = 12 * (octave + 1) + LETTER_PC[up] + alter  # C is middle C, MIDI 60
            length = abc_length(num, slashes, den, unit)
            j = m.end()
            tie = j < n and line[j] == "-"
            if tie:
                j += 1
            if chord is not None:
                note = Note(st["t"], float(length), pitch, 90, tie)
                chord.append(note)
            else:
                note = add_note(pitch, length, tie)
                bar().events.append((note.start, note))
                st["last"] = [note]
                st["t"] += note.dur
            i = j
            continue
        score.warnings.append(f"skipped unknown ABC character {c!r}")
        i += 1
    bar().length = st["t"]


def parse_ending(s):
    out = set()
    for part in s.split(","):
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out or {1}


# ---------------------------------------------------------------- ASCII tab

TUNINGS = {"guitar": [64, 59, 55, 50, 45, 40], "standard": [64, 59, 55, 50, 45, 40], "dropd": [64, 59, 55, 50, 45, 38],
           "dadgad": [62, 57, 55, 50, 45, 38], "openg": [62, 59, 55, 50, 43, 38], "bass": [43, 38, 33, 28],
           "bass5": [43, 38, 33, 28, 23], "guitar7": [64, 59, 55, 50, 45, 40, 35], "ukulele": [69, 64, 60, 67]}
TAB_LINE = re.compile(r"^\s*([A-Ga-g][#b]?)?\s*(\|\||\||:)?([-0-9|hpbrxsHPBX/\\~()<>.^*= ]+)\|?\s*$")


def parse_tuning(spec, count):
    if spec is None:
        return None
    s = spec.strip().lower().replace(" ", "")
    if s in TUNINGS:
        t = TUNINGS[s]
    else:
        parts = [p for p in re.split(r"[,]", spec) if p.strip()]
        if len(parts) < 2:
            raise NotationError(f"--tuning {spec!r}: name one ({', '.join(sorted(TUNINGS))}) or list pitches low to high like E2,A2,D3,G3,B3,E4")
        t = list(reversed([parse_pitch_name(p) for p in parts]))
    if len(t) != count:
        raise NotationError(f"--tuning has {len(t)} strings but the tab has {count}")
    return t


def tuning_from_spec(spec):
    """A tuning name or a low-to-high pitch list -> MIDI pitches, highest string first (None passes through)."""
    if not spec:
        return None
    key = spec.strip().lower().replace(" ", "")
    if key in TUNINGS:
        return list(TUNINGS[key])
    return parse_tuning(spec, len([p for p in spec.split(",") if p.strip()]))


def tab_systems(text):
    """Groups of consecutive tab lines (4-8 strings)."""
    systems, cur = [], []
    for line in text.splitlines():
        m = TAB_LINE.match(line)
        if m and line.count("-") >= 3:
            cur.append((m.group(1), m.group(3)))
        else:
            if len(cur) >= 4:
                systems.append(cur)
            cur = []
    if len(cur) >= 4:
        systems.append(cur)
    return systems


def parse_tab(text, tuning=None, step=None, bpm=None, program=None):
    systems = tab_systems(text)
    if not systems:
        raise NotationError("no tab found: expected 4-8 lines like e|---0---3---| with one line per string")
    count = len(systems[0])
    labels = [l for l, _ in systems[0]]
    tun = parse_tuning(tuning, count) if tuning else None
    score = Score()
    if tun is None:
        base = {4: TUNINGS["bass"], 5: TUNINGS["bass5"], 6: TUNINGS["guitar"], 7: TUNINGS["guitar7"]}.get(count)
        if base is None:
            raise NotationError(f"tab with {count} strings: give --tuning")
        tun = []
        for i, lab in enumerate(labels):
            if lab:
                pc = LETTER_PC[lab[0].upper()] + {"#": 1, "b": -1, "": 0}[lab[1:] or ""]
                cands = [12 * o + pc for o in range(1, 8)]
                tun.append(min(cands, key=lambda p: abs(p - base[i])))
            else:
                tun.append(base[i])
        if count == 4 and labels and all(labels) and [l.upper() for l in labels] == ["A", "E", "C", "G"]:
            tun = TUNINGS["ukulele"]
    onsets = []  # (column, string, pitch)
    col0 = 0
    for sysi, lines in enumerate(systems):
        if len(lines) != count:
            score.warnings.append(f"tab system {sysi + 1} has {len(lines)} strings, not {count}; skipped")
            continue
        width = max(len(b) for _, b in lines)
        rows = [b.ljust(width, "-") for _, b in lines]
        keep = [c for c in range(width) if not all(r[c] == "|" for r in rows)]  # bar lines take no time
        colmap = {c: k for k, c in enumerate(keep)}
        for s, r in enumerate(rows):
            c = 0
            mark = None
            while c < width:
                ch = r[c]
                if ch in "/\\s":
                    mark = ch
                elif ch == "~":
                    mine = [o for o in onsets if o[1] == s]
                    if mine:
                        mine[-1][3] = "~"
                elif ch == "|":
                    mark = None
                if ch.isdigit():
                    j = c
                    while j < width and r[j].isdigit() and j - c < 2:
                        j += 1
                    fret = int(r[c:j])
                    if fret > 24 and j - c == 2:  # two single-digit frets side by side
                        fret, j = int(r[c]), c + 1
                    if c in colmap:
                        onsets.append([col0 + colmap[c], s, tun[s] + fret, None, mark])
                    mark = None
                    c = j
                    continue
                c += 1
        col0 += len(keep)
    if not onsets:
        raise NotationError("the tab has no fret numbers")
    cols = sorted({o[0] for o in onsets})
    gaps = sorted(b - a for a, b in zip(cols, cols[1:]) if b > a)
    med = gaps[len(gaps) // 2] if gaps else 2
    col_beats = float(step) if step else 0.5 / med  # the usual spacing between notes counts as an eighth
    if not step:
        score.warnings.append(f"tab has no rhythm: each column taken as {col_beats:g} beats (the usual gap between notes = an eighth note); set --tab-step to change")
    tr = Track("tab", program if program is not None else (33 if count in (4, 5) and tun[0] < 50 else 25))
    last_on_string = {}
    for col, s, p, vib, mark in sorted(onsets, key=lambda o: (o[0], o[1])):
        prev = last_on_string.get(s)
        cur = prev.pitch + (prev.glide[-1][1] if prev.glide else 0) if prev is not None else None
        if mark and prev is not None and abs(p - cur) <= 12:  # a slide: the same pluck glides on, no new note
            prev.glide.append((col * col_beats - prev.start, p - prev.pitch))
            prev.vib = prev.vib or vib == "~"
            continue
        if mark and prev is not None:
            score.warnings.append(f"slide of {abs(p - cur)} semitones at column {col}: more than the 12 a pitch bend reaches, re-plucked")
        if prev is not None:
            prev.dur = min(prev.dur, col * col_beats - prev.start)
        n = Note(col * col_beats, 4.0, p, 90)
        if mark and prev is None and mark in "/\\":
            n.slide_in = -2 if mark == "/" else 2
        n.vib = vib == "~"
        tr.notes.append(n)
        last_on_string[s] = n
    end = (cols[-1] + med) * col_beats
    for n in tr.notes:
        hold = (n.glide[-1][0] if n.glide else 0.0) + 2.0
        n.dur = max(min(n.dur, end - n.start, hold), col_beats)
    slid = [n for n in tr.notes if n.bent()]
    if slid:  # its own track (own MIDI channel), so a bend never drags other strings along
        tr.notes = [n for n in tr.notes if not n.bent()]
        sl = Track("tab slide", tr.program)
        sl.notes = slid
        if tr.notes:
            score.tracks.append(tr)
        score.tracks.append(sl)
        score.warnings.append(f"{len(slid)} slide or vibrato notes play as one pluck with a pitch-bend glide (range +-12)")
    else:
        score.tracks.append(tr)
    score.tempos = [(0.0, float(bpm or 100))]
    score.tuning = tun
    score.title = "tab"
    return score


# ---------------------------------------------------------------- MusicXML

STEP_PC = LETTER_PC


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def read_musicxml_bytes(path):
    p = Path(path)
    if p.suffix.lower() == ".mxl":
        with zipfile.ZipFile(p) as z:
            root = None
            if "META-INF/container.xml" in z.namelist():
                c = ET.fromstring(z.read("META-INF/container.xml"))
                for el in c.iter():
                    if _local(el.tag) == "rootfile" and el.get("full-path"):
                        root = el.get("full-path")
                        break
            if root is None:
                root = next(n for n in z.namelist() if n.endswith((".xml", ".musicxml")) and not n.startswith("META-INF"))
            return z.read(root)
    return p.read_bytes()


def parse_musicxml(data):
    root = ET.fromstring(data)
    for el in root.iter():
        el.tag = _local(el.tag)
    if root.tag == "score-timewise":
        raise NotationError("timewise MusicXML is not supported; export partwise from the notation program")
    score = Score()
    t = root.find("work/work-title")
    if t is None:
        t = root.find("movement-title")
    if t is not None and t.text:
        score.title = t.text.strip()
    names, programs = {}, {}
    for sp in root.iter("score-part"):
        pid = sp.get("id")
        pn = sp.find("part-name")
        names[pid] = (pn.text or pid).strip() if pn is not None else pid
        mp = sp.find("midi-instrument/midi-program")
        if mp is not None and mp.text:
            programs[pid] = max(0, int(mp.text) - 1)
        if sp.find("midi-instrument/midi-channel") is not None and (sp.findtext("midi-instrument/midi-channel") or "").strip() == "10":
            programs[pid] = -1
    tempos = []
    for part in root.iter("part"):
        pid = part.get("id")
        bars, div = [], 1.0
        first = not score.tracks
        for meas in part.iter("measure"):
            b = Bar()
            cur, maxt, last_start = 0.0, 0.0, 0.0
            for el in meas:
                tag = el.tag
                if tag == "attributes":
                    d = el.findtext("divisions")
                    if d:
                        div = float(d)
                    if first:
                        tb, tt = el.findtext("time/beats"), el.findtext("time/beat-type")
                        if tb and tt and tb.isdigit():
                            if not bars:
                                score.meter = (int(tb), int(tt))
                        f = el.findtext("key/fifths")
                        if f is not None and score.key is None:
                            score.key = (int(f), "minor" if (el.findtext("key/mode") or "").lower() == "minor" else "major")
                elif tag == "note":
                    if el.find("grace") is not None or el.find("cue") is not None:
                        continue
                    dur = float(el.findtext("duration") or 0) / div
                    is_chord = el.find("chord") is not None
                    start = last_start if is_chord else cur
                    if el.find("rest") is None:
                        pe = el.find("pitch") if el.find("pitch") is not None else el.find("unpitched")
                        if pe is not None and el.find("pitch") is not None:
                            step = pe.findtext("step")
                            alter = float(pe.findtext("alter") or 0)
                            octv = int(pe.findtext("octave"))
                            pitch = 12 * (octv + 1) + STEP_PC[step] + int(round(alter))
                        else:
                            pitch = 38  # unpitched: a snare on the drum channel
                        ties = [x.get("type") for x in el.findall("tie")]
                        n = Note(start, dur, pitch, 90, "start" in ties)
                        b.events.append((start, n))
                    if not is_chord:
                        last_start = cur
                        cur += dur
                    maxt = max(maxt, cur)
                elif tag == "backup":
                    cur -= float(el.findtext("duration") or 0) / div
                elif tag == "forward":
                    cur += float(el.findtext("duration") or 0) / div
                    maxt = max(maxt, cur)
                elif tag in ("direction", "sound"):
                    snd = el if tag == "sound" else el.find(".//sound")
                    if snd is not None and snd.get("tempo") and first:
                        tempos.append((len(bars), cur, float(snd.get("tempo"))))
                elif tag == "barline":
                    rep = el.find("repeat")
                    if rep is not None:
                        if rep.get("direction") == "forward":
                            b.start_repeat = True
                        else:
                            b.end_repeat = True
                    en = el.find("ending")
                    if en is not None and en.get("type") == "start":
                        b.ending = parse_ending(en.get("number", "1").replace(" ", ""))
            b.length = maxt
            bars.append(b)
        if first:
            first_bars = bars
        prog = programs.get(pid, 0)
        tr = Track(names.get(pid, pid), max(prog, 0), prog == -1)
        bars_to_notes(expand_bars(bars), tr)
        score.tracks.append(tr)
    if tempos:
        starts, acc = [], 0.0
        for b in first_bars:
            starts.append(acc)
            acc += b.length
        tm = [(starts[i] + off if i < len(starts) else 0.0, bpm) for i, off, bpm in tempos]
        score.tempos = [(0.0, tm[0][1])] + [x for x in tm[1:] if x[0] > 0]
    else:
        score.warnings.append("no tempo marking; rendered at 120 quarter notes a minute (set --bpm)")
    if any(any(b.end_repeat for b in first_bars) for _ in [0]):
        score.warnings.append("repeats were played out; tempo changes after a repeat are placed by the written bars")
    if not score.notes():
        raise NotationError("no notes found in the MusicXML")
    return score


def fmt_dur_type(units):
    """16th-note units -> (type, dots) when one notehead can show it."""
    table = {16: ("whole", 0), 12: ("half", 1), 8: ("half", 0), 6: ("quarter", 1), 4: ("quarter", 0),
             3: ("eighth", 1), 2: ("eighth", 0), 1: ("16th", 0), 24: ("whole", 1)}
    return table.get(units)


def split_units(units):
    out = []
    for size in (16, 12, 8, 6, 4, 3, 2, 1):
        while units >= size:
            out.append(size)
            units -= size
    return out


# ---------------------------------------------------------------- quantised stream (shared by ABC, MusicXML and tab writers)

def quantised_stream(track, grid, bar_units, total_units=None):
    """A track -> bars of (units, [pitches] or [] for a rest, tie_out) events on a grid of `grid` steps a beat."""
    ons = {}
    for n in track.notes:
        s = int(round(n.start * grid))
        e = max(int(round(n.end() * grid)), s + 1)
        ons.setdefault(s, []).append((e, n.pitch))
    starts = sorted(ons)
    events = []  # (start, end, pitches)
    for i, s in enumerate(starts):
        nxt = starts[i + 1] if i + 1 < len(starts) else None
        e = max(x[0] for x in ons[s])
        if nxt is not None:
            e = min(e, nxt)
        if getattr(track, "mono", False):  # one line: two notes snapped to one slot keep the longer
            events.append((s, e, [max(ons[s])[1]]))
            continue
        events.append((s, e, sorted({x[1] for x in ons[s]})))
    end = total_units or (events[-1][1] if events else 0)
    nbars = max(1, -(-end // bar_units))
    bars = [[] for _ in range(nbars)]
    t = 0
    seq = []
    for s, e, ps in events:
        if s > t:
            seq.append((t, s, []))
        seq.append((s, e, ps))
        t = e
    if t < nbars * bar_units:
        seq.append((t, nbars * bar_units, []))
    for s, e, ps in seq:
        while s < e:
            bi = s // bar_units
            bend = (bi + 1) * bar_units
            seg_end = min(e, bend)
            pieces = split_units(seg_end - s)
            for k, u in enumerate(pieces):
                last = (k == len(pieces) - 1) and seg_end == e
                bars[bi].append((u, ps, bool(ps) and not last))
            s = seg_end
    return bars


def spell(pitch, fifths):
    names = NAMES_SHARP if fifths >= 0 else NAMES_FLAT
    nm = names[pitch % 12]
    return nm[0], {"#": 1, "b": -1}.get(nm[1:], 0), pitch // 12 - 1


def write_abc(score, grid=4):
    fifths, mode = score.key or estimate_key(score.notes())
    num, den = score.meter
    bar_units = int(round(4 * grid * num / den))
    L = 4 * grid  # L:1/(4*grid) -> one unit
    bpm = score.tempos[0][1]
    lines = ["X:1", f"T:{score.title or 'Untitled'}", f"M:{num}/{den}", f"L:1/{L}", f"Q:1/4={int(round(bpm))}"]
    kn = key_name(fifths, mode)
    lines.append("K:" + kn.split()[0] + ("m" if mode == "minor" else ""))
    total = int(round(score.length_beats() * grid))
    sig = key_signature(fifths)
    for vi, tr in enumerate(score.tracks, 1):
        if len(score.tracks) > 1:
            lines.append(f'V:{vi} name="{tr.name or vi}"')
            lines.append(f"%%MIDI program {tr.program}")
        bars = quantised_stream(tr, grid, bar_units, total)
        out_bars = []
        for bar in bars:
            acc = {}
            toks = []
            for units, ps, tie in bar:
                ln = "" if units == 1 else str(units)
                if not ps:
                    toks.append("z" + ln)
                    continue
                heads = []
                for p in ps:
                    letter, alter, octv = spell(p, fifths)
                    k = (letter, octv)
                    cur = acc.get(k, sig[letter])
                    a = ""
                    if alter != cur:
                        a = {1: "^", -1: "_", 0: "=", 2: "^^", -2: "__"}[alter]
                        acc[k] = alter
                    if octv >= 5:
                        head = letter.lower() + "'" * (octv - 5)
                    else:
                        head = letter + "," * (4 - octv)
                    heads.append(a + head)
                body = heads[0] if len(heads) == 1 else "[" + "".join(heads) + "]"
                toks.append(body + ln + ("-" if tie else ""))
            out_bars.append(" ".join(toks))
        for i in range(0, len(out_bars), 4):
            chunk = out_bars[i:i + 4]
            lines.append(" | ".join(chunk) + (" |]" if i + 4 >= len(out_bars) else " |"))
    return "\n".join(lines) + "\n"


def write_musicxml(score, grid=4):
    fifths, mode = score.key or estimate_key(score.notes())
    num, den = score.meter
    bar_units = int(round(4 * grid * num / den))
    total = int(round(score.length_beats() * grid))
    root = ET.Element("score-partwise", version="4.0")
    w = ET.SubElement(root, "work")
    ET.SubElement(w, "work-title").text = score.title or "Untitled"
    pl = ET.SubElement(root, "part-list")
    for i, tr in enumerate(score.tracks, 1):
        sp = ET.SubElement(pl, "score-part", id=f"P{i}")
        ET.SubElement(sp, "part-name").text = tr.name or f"Part {i}"
        mi = ET.SubElement(sp, "midi-instrument", id=f"P{i}-I1")
        ET.SubElement(mi, "midi-channel").text = "10" if tr.drums else str(min(i, 9) if i < 10 else i + 1)
        ET.SubElement(mi, "midi-program").text = str(tr.program + 1)
    for i, tr in enumerate(score.tracks, 1):
        part = ET.SubElement(root, "part", id=f"P{i}")
        low = min((n.pitch for n in tr.notes), default=60)
        for bi, bar in enumerate(quantised_stream(tr, grid, bar_units, total), 1):
            m = ET.SubElement(part, "measure", number=str(bi))
            if bi == 1:
                at = ET.SubElement(m, "attributes")
                ET.SubElement(at, "divisions").text = str(grid)
                k = ET.SubElement(at, "key")
                ET.SubElement(k, "fifths").text = str(fifths)
                ET.SubElement(k, "mode").text = mode
                tm = ET.SubElement(at, "time")
                ET.SubElement(tm, "beats").text = str(num)
                ET.SubElement(tm, "beat-type").text = str(den)
                cl = ET.SubElement(at, "clef")
                ET.SubElement(cl, "sign").text = "F" if low < 55 else "G"
                ET.SubElement(cl, "line").text = "4" if low < 55 else "2"
                d = ET.SubElement(m, "direction", placement="above")
                dt = ET.SubElement(d, "direction-type")
                mt = ET.SubElement(dt, "metronome")
                ET.SubElement(mt, "beat-unit").text = "quarter"
                ET.SubElement(mt, "per-minute").text = str(int(round(score.tempos[0][1])))
                ET.SubElement(d, "sound", tempo=str(round(score.tempos[0][1], 2)))
            tie_in = getattr(tr, "_tie_in", set())
            for units, ps, tie in bar:
                heads = ps or [None]
                for hi, p in enumerate(heads):
                    ne = ET.SubElement(m, "note")
                    if hi:
                        ET.SubElement(ne, "chord")
                    if p is None:
                        ET.SubElement(ne, "rest")
                    else:
                        letter, alter, octv = spell(p, fifths)
                        pe = ET.SubElement(ne, "pitch")
                        ET.SubElement(pe, "step").text = letter
                        if alter:
                            ET.SubElement(pe, "alter").text = str(alter)
                        ET.SubElement(pe, "octave").text = str(octv)
                    ET.SubElement(ne, "duration").text = str(units)
                    if p is not None and p in tie_in:
                        ET.SubElement(ne, "tie", type="stop")
                    if tie:
                        ET.SubElement(ne, "tie", type="start")
                    ty = fmt_dur_type(units * 4 // grid) if grid != 4 else fmt_dur_type(units)
                    if ty:
                        ET.SubElement(ne, "type").text = ty[0]
                        for _ in range(ty[1]):
                            ET.SubElement(ne, "dot")
                    if p is not None and (tie or p in tie_in):
                        nt = ET.SubElement(ne, "notations")
                        if p in tie_in:
                            ET.SubElement(nt, "tied", type="stop")
                        if tie:
                            ET.SubElement(nt, "tied", type="start")
                tie_in = set(ps) if tie else set()
            tr._tie_in = tie_in
    _indent(root)
    body = ET.tostring(root, encoding="unicode")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" '
            '"http://www.musicxml.org/dtds/partwise.dtd">\n' + body + "\n")


def _indent(el, level=0):
    pad = "\n" + "  " * level
    if len(el):
        if not el.text or not el.text.strip():
            el.text = pad + "  "
        for ch in el:
            _indent(ch, level + 1)
        if not ch.tail or not ch.tail.strip():
            ch.tail = pad
    if level and (not el.tail or not el.tail.strip()):
        el.tail = pad


def write_tab(score, tuning=None, grid=4, bars_per_line=4, max_fret=15):
    tun = tuning or getattr(score, "tuning", None) or TUNINGS["guitar"]
    nstr = len(tun)
    num, den = score.meter
    bar_units = int(round(4 * grid * num / den))
    total = int(round(score.length_beats() * grid))
    notes = [n for t in score.tracks for n in t.notes]
    tr = Track("all")
    tr.notes = notes
    tr.mono = len(score.tracks) == 1 and getattr(score.tracks[0], "mono", False)
    bars = quantised_stream(tr, grid, bar_units, total)
    low = min(tun)
    warnings = []
    hand = 0
    cols_per_unit = 2 if grid <= 4 else 1
    out_bars = []
    for bar in bars:
        cols = [["-"] * (bar_units * cols_per_unit) for _ in range(nstr)]
        pos = 0
        for units, ps, tie in bar:
            used = set()
            for p in sorted(ps, reverse=True):
                opts = [(s, p - tun[s]) for s in range(nstr) if s not in used and 0 <= p - tun[s] <= max_fret]
                if not opts:
                    warnings.append(f"{midi_name(p)} is outside the tuning (lowest {midi_name(low)}); left out")
                    continue
                s, f = min(opts, key=lambda o: (abs(o[1] - hand) if o[1] else 0) + 0.3 * o[1])
                used.add(s)
                if f:
                    hand = f
                txt = str(f)
                c = pos * cols_per_unit
                for k, ch in enumerate(txt):
                    if c + k < len(cols[s]):
                        cols[s][c + k] = ch
            pos += units
        out_bars.append(["".join(r) for r in cols])
    labels = [NAMES_SHARP[p % 12] for p in tun]
    if nstr == 6 and tun == TUNINGS["guitar"]:
        labels[0] = "e"
    wl = max(len(x) for x in labels)
    lines = [f"{score.title or 'tab'}  (tuning {' '.join(midi_name(p) for p in reversed(tun))}; {cols_per_unit} columns = one 1/{4 * grid} note)"]
    for i in range(0, len(out_bars), bars_per_line):
        chunk = out_bars[i:i + bars_per_line]
        for s in range(nstr):
            lines.append(labels[s].ljust(wl) + "|" + "|".join(b[s] for b in chunk) + "|")
        lines.append("")
    return "\n".join(lines), sorted(set(warnings))


# ---------------------------------------------------------------- MIDI

def _vlq(v):
    out = [v & 0x7F]
    v >>= 7
    while v:
        out.insert(0, (v & 0x7F) | 0x80)
        v >>= 7
    return bytes(out)


# ---------------------------------------------------------------- procwright JSON
# procwright (pcg.py) prints seeded music as JSON: `chords` (SATB voicings with
# roman numerals), `melody` (a lead over a progression, 16 steps a bar) and
# `rhythm` (drum step patterns plus a melody). A file holding one of those, or
# {"chords": <chords JSON>, "melody": <melody JSON>, "rhythm": <rhythm JSON>},
# reads as a Score; the roman numerals become labels for the clip's chord strip.
PCG_DRUMS = {"kick": 36, "snare": 38, "hat": 42, "clap": 39, "rim": 37, "tom": 45}


def is_procwright(doc):
    if not isinstance(doc, dict):
        return False
    if "patterns" in doc and "steps" in doc:
        return True
    if isinstance(doc.get("chords"), list) and doc["chords"] and isinstance(doc["chords"][0], dict) and "satb" in doc["chords"][0]:
        return True
    if "notes" in doc and "steps_per_bar" in doc:
        return True
    return any(isinstance(doc.get(k), dict) and is_procwright(doc[k]) for k in ("chords", "melody", "rhythm"))


def parse_procwright(doc, chord_beats=None):
    """procwright chords / melody / rhythm JSON (or a dict of them) -> Score.
    Chords alone hold `chord_beats` beats each (default 2, the last twice as long,
    as pcg.py renders them); beside a melody each chord lasts one bar."""
    if not is_procwright(doc):
        raise NotationError("not procwright JSON: expected chords (satb), melody (steps_per_bar) or rhythm (patterns)")
    score = Score()
    score.title = "procwright"
    score._labels = []
    parts = {}
    if isinstance(doc.get("chords"), list):
        parts["chords"] = doc
    elif "patterns" in doc:
        parts["rhythm"] = doc
    elif "steps_per_bar" in doc:
        parts["melody"] = doc
    else:
        parts = {k: doc[k] for k in ("chords", "melody", "rhythm") if isinstance(doc.get(k), dict)}
    mel = parts.get("melody")
    prog = parts.get("chords")
    if mel:
        spb = float(mel.get("steps_per_bar", 16))
        step = 4.0 / spb
        tr = Track("melody", 80)
        for n in mel["notes"]:
            tr.notes.append(Note(n["step"] * step, n["dur"] * step, n["midi"], 100 if n.get("strong") else 88))
        score.tracks.append(tr)
        if not prog:
            for b, rn in enumerate(mel.get("roman", [])):
                score._labels.append((b * 4.0, 4.0, rn))
        key = mel.get("key", "")
    if prog:
        n_ch = len(prog["chords"])
        if mel:
            durs = [4.0] * n_ch
        else:
            beats = float(chord_beats or 2)
            durs = [beats] * n_ch
            durs[-1] *= 2
        pad, bass = Track("chords", 48), Track("bass", 32)
        t = 0.0
        for c, d in zip(prog["chords"], durs):
            satb = c["satb"]
            for m in satb[:3]:
                pad.notes.append(Note(t, d * 0.97, m, 70))
            bass.notes.append(Note(t, d * 0.9, satb[3] - (12 if mel else 0), 85))
            score._labels.append((t, d, c.get("roman", "")))
            t += d
        score.tracks += [pad, bass]
        key = prog.get("key", "")
    rh = parts.get("rhythm")
    if rh:
        steps = float(rh["steps"])
        step = 4.0 / steps
        drums = Track("drums", 0, drums=True)
        for name, pat in sorted(rh["patterns"].items()):
            if name == "melody":
                continue
            pitch = PCG_DRUMS.get(name, 45)
            for i, ch in enumerate(pat):
                if ch == "x":
                    drums.notes.append(Note(i * step, step, pitch, 95 if name != "hat" else 70))
        lead = Track("lead", 80)
        for n in rh.get("notes", []):
            lead.notes.append(Note(n["step"] * step, n["dur"] * step, n["midi"], 90))
        score.tracks += [t for t in (drums, lead) if t.notes]
        if not (mel or prog):
            key = "%s %s" % (midi_name(rh.get("root_midi", 57))[:-1], rh.get("scale", "minor"))
    m = re.match(r"([A-G][#b]?)\s+(major|minor)", key or "")
    if m and m.group(1) in MAJOR_FIFTHS:
        f = MAJOR_FIFTHS[m.group(1)] + (-3 if m.group(2) == "minor" else 0)
        if -7 <= f <= 7:
            score.key = (f, m.group(2))
    return score


DRUM_ROW = {35: "kick", 36: "kick", 37: "rim", 38: "snare", 39: "clap", 40: "snare", 42: "hat", 44: "hat", 46: "openhat",
            49: "crash", 51: "ride"}


def clip_events(score):
    """Score -> avclip.py event list (seconds): pitched notes by name, drums by
    part, bass apart, and chord labels (procwright roman numerals) on the strip."""
    ev = []
    for tr in score.tracks:
        grp = "drum" if tr.drums else ("bass" if tr.name == "bass" else "note")
        for n in tr.notes:
            t0, t1 = score.seconds(n.start), score.seconds(n.end())
            if tr.drums:
                row = DRUM_ROW.get(n.pitch, "tom" if 41 <= n.pitch <= 50 else "perc")
                ev.append({"t": round(t0, 6), "d": round(t1 - t0, 6), "row": row, "label": row, "group": "drum", "midi": None})
            else:
                nm = midi_name(n.pitch)
                ev.append({"t": round(t0, 6), "d": round(t1 - t0, 6), "row": nm, "label": nm, "group": grp, "midi": n.pitch})
    for b0, bd, lab in getattr(score, "_labels", None) or []:
        t0, t1 = score.seconds(b0), score.seconds(b0 + bd)
        ev.append({"t": round(t0, 6), "d": round(t1 - t0, 6), "row": "chord", "label": lab, "group": "chord", "midi": None})
    ev.sort(key=lambda e: (e["t"], e["row"]))
    return ev


def spread(scores):
    """Expressive range over several scores (procwright's --range idea): per score
    the note count, notes per beat, pitch span and pitch classes; across them
    min/max and a flag when every score has the same note fingerprint."""
    rows, prints = [], set()
    for name, sc in scores:
        ns = [n for t in sc.tracks if not t.drums for n in t.notes]
        beats = max(sc.length_beats(), 1e-9)
        ps = [n.pitch for n in ns]
        rows.append({"score": name, "notes": len(sc.notes()), "density": round(len(sc.notes()) / beats, 3),
                     "span": (max(ps) - min(ps)) if ps else 0, "pitch_classes": len({p % 12 for p in ps}),
                     "low": midi_name(min(ps)) if ps else None, "high": midi_name(max(ps)) if ps else None})
        prints.add(tuple(sorted((round(n.start, 3), n.pitch) for n in sc.notes())))
    out = {"scores": rows}
    for k in ("notes", "density", "span", "pitch_classes"):
        vals = [r[k] for r in rows]
        out[k] = {"min": min(vals), "max": max(vals)} if vals else None
    out["distinct"] = len(prints)
    out["samey"] = len(rows) > 1 and len(prints) == 1
    return out


def write_midi(score, path, tpq=480, mark=None):
    """Write a type 1 MIDI file. `mark` goes in as a text event, so that a later run knows its own file."""
    tracks = []
    meta = bytearray()
    evs = [(int(round(b * tpq)), 0, b"\xff\x51\x03" + int(round(60000000 / bpm)).to_bytes(3, "big")) for b, bpm in score.tempos]
    num, den = score.meter
    evs.append((0, 0, b"\xff\x58\x04" + bytes([num, int(math.log2(den)), 24, 8])))
    if score.key:
        evs.append((0, 0, b"\xff\x59\x02" + struct.pack("bB", score.key[0], 1 if score.key[1] == "minor" else 0)))
    if score.title:
        t = score.title.encode("utf-8")[:120]
        evs.append((0, 0, b"\xff\x03" + _vlq(len(t)) + t))
    if mark:
        evs.append((0, 0, b"\xff\x01" + _vlq(len(mark)) + mark))
    tracks.append(_track_bytes(evs))
    ch_next = 0
    for tr in score.tracks:
        if tr.drums:
            ch = 9
        else:
            ch = ch_next
            ch_next += 1
            if ch_next == 9:
                ch_next = 10
            ch = min(ch, 15)
        evs = []
        nm = (tr.name or "").encode("utf-8")[:60]
        if nm:
            evs.append((0, 0, b"\xff\x03" + _vlq(len(nm)) + nm))
        evs.append((0, 1, bytes([0xC0 | ch, tr.program & 0x7F])))
        if any(n.bent() for n in tr.notes):
            for cc, v in ((101, 0), (100, 0), (6, BEND_RANGE), (38, 0), (101, 127), (100, 127)):  # RPN 0: bend range +-12
                evs.append((0, 1, bytes([0xB0 | ch, cc, v])))
            for n in tr.notes:
                if not n.bent():
                    continue
                spb = score.seconds(n.start + 1) - score.seconds(n.start)
                s0 = int(round(n.start * tpq))
                for t, semi in bend_curve(n, spb):
                    v = max(0, min(16383, int(round(8192 + semi / BEND_RANGE * 8192))))
                    evs.append((s0 + int(round(t / spb * tpq)), 1, bytes([0xE0 | ch, v & 0x7F, v >> 7])))
                evs.append((max(int(round(n.end() * tpq)), s0 + 1), 1, bytes([0xE0 | ch, 0, 64])))
        for n in tr.notes:
            if n.pitch < 0 or n.pitch > 127:
                continue
            s = int(round(n.start * tpq))
            e = max(int(round(n.end() * tpq)), s + 1)
            evs.append((s, 2, bytes([0x90 | ch, n.pitch, max(1, min(127, n.vel))])))
            evs.append((e, 0, bytes([0x80 | ch, n.pitch, 0])))
        tracks.append(_track_bytes(evs))
    data = b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), tpq) + b"".join(tracks)
    Path(path).write_bytes(data)
    return path


BEND_RANGE = 12


def bend_curve(n, spb, step=0.01):
    """A bent note's pitch path, sampled every `step` s: [(seconds after start, semitones from n.pitch)].
    Slide rules: each glide takes 90-320 ms (longer for wider moves), overshoots by 0.08 and settles in 200 ms;
    held stretches over 0.6 s (or marked ~) get late, eased-in vibrato, 5 Hz and +-0.3 semitones."""
    dur = n.dur * spb
    pts = [(0.0, float(n.slide_in))]
    if n.slide_in:
        sg = -1 if n.slide_in > 0 else 1
        pts += [(0.12, 0.08 * sg), (0.32, 0.0)]
    cur, holds, hold0 = 0.0, [], 0.32 if n.slide_in else 0.0
    for tb, d in n.glide:
        t = tb * spb
        g = min(0.32, 0.09 + 0.03 * abs(d - cur))
        sg = 1 if d > cur else -1
        pts = [q for q in pts if q[0] < t]
        holds.append((hold0, t))
        pts += [(t, cur), (t + g, d + 0.08 * sg), (t + g + 0.2, float(d))]
        cur, hold0 = float(d), t + g + 0.2
    holds.append((hold0, dur))
    lead = 0.15 if n.vib else 0.3
    out, k, j = [], 0, 0
    while k * step <= dur:
        t = k * step
        while j + 1 < len(pts) and pts[j + 1][0] <= t:
            j += 1
        if j + 1 < len(pts):
            (ta, a), (tb2, b) = pts[j], pts[j + 1]
            v = a + (b - a) * (t - ta) / max(tb2 - ta, 1e-9)
        else:
            v = pts[j][1]
        for h0, h1 in holds:
            if h0 <= t < h1 and (h1 - h0 > 0.6 or n.vib) and t >= h0 + lead:
                tt = t - h0 - lead
                v += 0.3 * min(1.0, tt / 0.5) * math.sin(2 * math.pi * 5.0 * tt)
        out.append((round(t, 4), v))
        k += 1
    return out


def string_note(buf, rate, i0, dur, pitch, vel, curve, rng, release=0.12):
    """One plucked steel string whose pitch follows `curve` (a port of a numpy slide-guitar model: harmonics from
    a single pluck, a bar-glide scrape that follows the pitch speed). Stdlib, so a few partials keep it quick."""
    n = int((dur + release) * rate)
    step = curve[1][0] - curve[0][0] if len(curve) > 1 else 0.01
    parts = []
    for k in range(1, 13):
        a = abs(math.sin(k * math.pi * 0.13)) / (k ** 1.05)
        if a > 1e-3:
            parts.append((k * (1 + 0.00008 * k * k), a, math.exp(-(0.45 + 0.035 * k ** 1.5) / rate), rng.random() * 6.28))
    env = [1.0] * len(parts)
    ph = [q[3] for q in parts]
    a0 = 0.35 * (min(127, vel + 8) / 127.0) ** 1.6
    last = curve[0][1]
    for i in range(n):
        j = i0 + i
        if j >= len(buf):
            break
        t = i / rate
        ci = min(int(t / step), len(curve) - 1)
        semi = curve[ci][1]
        if ci + 1 < len(curve):
            semi += (curve[ci + 1][1] - semi) * (t / step - ci)
        f = 440.0 * 2 ** ((pitch + semi - 69) / 12.0)
        s = 0.0
        for q, (mul, a, dec, _) in enumerate(parts):
            fk = f * mul
            ph[q] += 2 * math.pi * fk / rate
            env[q] *= dec
            if fk < rate * 0.45:
                s += a * env[q] * math.sin(ph[q])
        damp = 1.0 if t < dur else max(0.0, 1 - (t - dur) / release) ** 2
        speed = abs(semi - last) * rate
        last = semi
        scrape = (0.004 + 0.0025 * min(speed, 40)) * (rng.random() * 2 - 1) * (vel / 127.0)
        buf[j] += (a0 * min(1.0, t / 0.0025) * s + scrape) * damp


def _track_bytes(evs):
    evs.sort(key=lambda e: (e[0], e[1]))
    body, last = bytearray(), 0
    for t, _, msg in evs:
        body += _vlq(t - last) + msg
        last = t
    body += b"\x00\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(body)) + bytes(body)


def parse_midi(data):
    if data[:4] != b"MThd":
        raise NotationError("not a MIDI file (no MThd header)")
    _, fmt, ntr, div = struct.unpack(">IHHH", data[4:14])
    if div & 0x8000:
        raise NotationError("SMPTE-timed MIDI is not supported")
    tpq = div
    pos = 8 + struct.unpack(">I", data[4:8])[0]
    score = Score()
    tempos = []
    groups = {}  # (track, channel) -> Track
    for ti in range(ntr):
        if data[pos:pos + 4] != b"MTrk":
            break
        ln = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        p, end = pos + 8, pos + 8 + ln
        pos = end
        t, status, name, active, progs = 0, 0, "", {}, {}
        while p < end:
            v = 0
            while True:
                b = data[p]
                p += 1
                v = (v << 7) | (b & 0x7F)
                if not b & 0x80:
                    break
            t += v
            b = data[p]
            if b == 0xFF:
                typ = data[p + 1]
                p += 2
                ml = 0
                while True:
                    c = data[p]
                    p += 1
                    ml = (ml << 7) | (c & 0x7F)
                    if not c & 0x80:
                        break
                body = data[p:p + ml]
                p += ml
                if typ == 0x51 and ml == 3:
                    tempos.append((t / tpq, 60000000 / int.from_bytes(body, "big")))
                elif typ == 0x58 and ml >= 2 and not score.notes():
                    score.meter = (body[0], 2 ** body[1])
                elif typ == 0x59 and ml == 2 and score.key is None:
                    score.key = (struct.unpack("b", body[:1])[0], "minor" if body[1] else "major")
                elif typ == 0x03:
                    name = body.decode("utf-8", "replace")
                    if ti == 0 and not score.title:
                        score.title = name
                continue
            if b in (0xF0, 0xF7):
                p += 1
                ml = 0
                while True:
                    c = data[p]
                    p += 1
                    ml = (ml << 7) | (c & 0x7F)
                    if not c & 0x80:
                        break
                p += ml
                continue
            if b & 0x80:
                status = b
                p += 1
            kind, ch = status & 0xF0, status & 0x0F
            if kind in (0xC0, 0xD0):
                d1 = data[p]
                p += 1
                if kind == 0xC0:
                    progs[ch] = d1
                continue
            d1, d2 = data[p], data[p + 1]
            p += 2
            if kind == 0x90 and d2 > 0:
                active.setdefault((ch, d1), []).append((t, d2))
            elif kind == 0x80 or (kind == 0x90 and d2 == 0):
                st = active.get((ch, d1))
                if st:
                    t0, vel = st.pop(0)
                    key = (ti, ch)
                    if key not in groups:
                        groups[key] = Track(name or f"track {ti} ch {ch + 1}", progs.get(ch, 0), ch == 9)
                    groups[key].program = progs.get(ch, groups[key].program)
                    groups[key].notes.append(Note(t0 / tpq, max(t - t0, 1) / tpq, d1, vel))
    score.tracks = [groups[k] for k in sorted(groups)]
    for tr in score.tracks:
        tr.notes.sort(key=lambda n: (n.start, n.pitch))
    tempos.sort()
    if tempos:
        score.tempos = [(0.0, tempos[0][1])] + [x for x in tempos[1:] if x[0] > 0]
    if not score.notes():
        raise NotationError("the MIDI file has no notes")
    return score


# ---------------------------------------------------------------- load any

def load(path, tuning=None, tab_step=None, bpm=None, program=None, chords=False, tune=None, root_chords=False):
    p = Path(path)
    ext = p.suffix.lower()
    if ext in (".mid", ".midi"):
        score = parse_midi(p.read_bytes())
        kind = "midi"
    elif ext in (".xml", ".musicxml", ".mxl"):
        score = parse_musicxml(read_musicxml_bytes(p))
        kind = "musicxml"
    elif ext == ".json":
        import json as _json
        try:
            doc = _json.loads(p.read_text(encoding="utf-8-sig"))
        except ValueError as e:
            raise NotationError(f"{p.name}: not valid JSON ({e})")
        score = parse_procwright(doc)
        kind = "procwright"
        if not bpm:
            bpm = 110 if "patterns" in doc else 80 if isinstance(doc.get("chords"), list) else 100
    else:
        text = p.read_text(encoding="utf-8", errors="replace")
        if ext == ".mws" or (MWS_SNIFF.search(text) and not re.search(r"(?m)^X:", text)):
            score = parse_mws(text)
            kind = "mws"
            chords = chords or bool(getattr(score, "_chords", None))  # chord lines are written to be heard
        elif ext == ".abc" or re.search(r"(?m)^K:", text) and re.search(r"(?m)^X:", text):
            score = parse_abc(text, tune)
            kind = "abc"
        elif tab_systems(text):
            score = parse_tab(text, tuning, tab_step, bpm, program)
            kind = "tab"
        else:
            raise NotationError(f"cannot tell what {p.name} holds: use .abc, .mws, .mid, .musicxml/.mxl, procwright .json, or a text file of ASCII tab")
    if bpm and kind == "midi":
        # MIDI is timed: keep every note where it sounds and count it in the new tempo (notation of a performance)
        if len(score.tempos) > 1:
            score.warnings.append("the MIDI has tempo changes; --bpm re-counted it from the first tempo only")
        k = float(bpm) / score.tempos[0][1]
        for n in score.notes():
            n.start *= k
            n.dur *= k
        score.tempos = [(0.0, float(bpm))]
    elif bpm:
        score.tempos = [(0.0, float(bpm))]
        score.warnings = [w for w in score.warnings if "rendered at 120" not in w]
    if program is not None and kind != "tab":
        for t in score.tracks:
            if not t.drums and t.name != "chords":
                t.program = program
    if chords and getattr(score, "_chords", None):
        add_chord_track(score, score._chords, max(score.length_beats(), getattr(score, "_chords_end", 0.0)),
                        root_position=root_chords)
    elif getattr(score, "_chords", None):
        score.warnings.append(f"{len(score._chords)} chord symbols were not played (add --chords to play them)")
    return score, kind


def key_fit(score):
    """Key-fit hint (after Foster, Generative Deep Learning 2e, ch. 11: check generated notes against the key).

    Compares the duration-weighted pitch-class histogram with the declared key (ABC K:, MIDI key signature,
    MusicXML fifths), or with the estimated key when none is declared, and lists out-of-key notes that land on
    a strong beat (the downbeat, and the half bar in 4/4-like meters). A short note reached and left by step
    (a passing or neighbour note) is allowed. Minor keys also accept the raised sixth and seventh."""
    lines = [t for t in score.tracks if not t.drums and t.notes]
    if not lines:
        return None
    declared = score.key is not None
    fifths, mode = score.key if declared else estimate_key([n for t in lines for n in t.notes])
    tonic = (fifths * 7) % 12 if mode == "major" else ((fifths * 7) - 3) % 12
    steps = [0, 2, 4, 5, 7, 9, 11] if mode == "major" else [0, 2, 3, 5, 7, 8, 9, 10, 11]
    scale = {(tonic + i) % 12 for i in steps}
    hist = [0.0] * 12
    for t in lines:
        for n in t.notes:
            hist[n.pitch % 12] += n.dur
    total = sum(hist) or 1
    outside = sum(h for pc, h in enumerate(hist) if pc not in scale) / total
    num, den = score.meter
    bar = num * 4.0 / den
    strong = [0.0] + ([bar / 2] if num % 2 == 0 and num >= 4 else [])
    flagged = []
    for t in lines:
        ns = sorted(t.notes, key=lambda n: (n.start, n.pitch))
        for i, n in enumerate(ns):
            if n.pitch % 12 in scale:
                continue
            pos = n.start % bar
            if not any(abs(pos - s) < 1e-6 for s in strong):
                continue
            prev, nxt = (ns[i - 1] if i else None), (ns[i + 1] if i + 1 < len(ns) else None)
            if (n.dur <= 0.5 and prev and nxt and 0 < abs(n.pitch - prev.pitch) <= 2
                    and 0 < abs(nxt.pitch - n.pitch) <= 2):
                continue  # passing or neighbour note
            flagged.append({"track": t.name, "bar": int(n.start // bar) + 1, "beat": round(pos + 1, 3),
                            "note": midi_name(n.pitch)})
    return {"key": key_name(fifths, mode), "declared": declared,
            "histogram": {NAMES_SHARP[pc]: round(h / total, 3) for pc, h in enumerate(hist) if h},
            "outside_share": round(outside, 3), "strong_beat_outside": flagged[:20],
            "flag": bool(flagged), "reading": "a hint, not an error: chromatic notes on strong beats can be meant; "
            "when the key was not declared it was estimated, so declare K: or a key signature"}


def _strong_beats(score):
    num, den = score.meter
    bar = num * 4.0 / den
    return bar, [0.0] + ([bar / 2] if num % 2 == 0 and num >= 4 else [])


def chord_fit(score):
    """Chord-fit hint: melody notes on strong beats that are not in the chord symbol sounding there (after Surmani and
    Manus, Alfred's Essentials of Music Theory, Book 3: chord tones on the beat, passing and neighbour tones between).
    Uses the score's chord symbols (ABC "Am", .mws chords:), whether or not they are played. The strong beats and the
    passing/neighbour exemption are key_fit's. Lines are every pitched part except the chord part."""
    chords = getattr(score, "_chords", None) or []
    spans = []
    for beat, sym in chords:
        parts = chord_parts(sym)
        if parts:
            root, _, iv, bass = parts
            spans.append((beat, {(root + i) % 12 for i in iv} | ({bass} if bass is not None else set()), sym))
    lines = [t for t in score.tracks if not t.drums and t.notes and t.name != "chords"]
    if not spans or not lines:
        return None
    bar, strong = _strong_beats(score)
    checked, flagged = 0, []
    for t in lines:
        ns = sorted(t.notes, key=lambda n: (n.start, n.pitch))
        for i, n in enumerate(ns):
            pos = n.start % bar
            if not any(abs(pos - s) < 1e-6 for s in strong) or n.start < spans[0][0] - 1e-6:
                continue
            at = [sp for sp in spans if sp[0] <= n.start + 1e-6][-1]
            checked += 1
            if n.pitch % 12 in at[1]:
                continue
            prev, nxt = (ns[i - 1] if i else None), (ns[i + 1] if i + 1 < len(ns) else None)
            # a passing or neighbour note: up to half a beat on the downbeat (key_fit's test), up to a beat on the half bar
            if (n.dur <= (0.5 if pos < 1e-6 else 1.0) and prev and nxt and 0 < abs(n.pitch - prev.pitch) <= 2
                    and 0 < abs(nxt.pitch - n.pitch) <= 2):
                continue
            flagged.append({"track": t.name, "bar": int(n.start // bar) + 1, "beat": round(pos + 1, 3),
                            "note": midi_name(n.pitch), "chord": at[2]})
    return {"chords": len(spans), "strong_beat_notes": checked, "outside_chord": flagged[:20], "flag": bool(flagged),
            "reading": "a hint, not an error: a suspension or appoggiatura on the beat can be meant; many of these "
            "mean the chord symbols and the melody disagree"}


ROMAN = ["I", "bII", "II", "bIII", "III", "IV", "#IV", "V", "bVI", "VI", "bVII", "VII"]  # degrees of the major scale
ROMAN_MINOR = ["I", "bII", "II", "III", "#III", "IV", "#IV", "V", "VI", "#VI", "VII", "#VII"]  # of the natural minor
ROMAN_SUFFIX = {"7": "7", "9": "9", "maj7": "maj7", "m7": "7", "dim7": "o7", "m7b5": "7b5", "dim": "o", "6": "6",
                "m6": "6", "sus4": "sus4", "sus2": "sus2", "7sus4": "7sus4", "aug": "+", "+": "+"}


def _roman(sym, tonic, mode="major"):
    """(Roman numeral against the tonic, is it a dominant: a major-third chord on the fifth degree)."""
    root, qual, iv, _ = chord_parts(sym)
    num = (ROMAN if mode == "major" else ROMAN_MINOR)[(root - tonic) % 12]
    if 3 in iv and 4 not in iv:
        num = num.lower()
    dominant = (root - tonic) % 12 == 7 and 4 in iv and 8 not in iv and 11 not in iv
    return num + ROMAN_SUFFIX.get(qual, ""), dominant


def cadence(score):
    """Name the last two chord symbols in Roman numerals against the declared (or estimated) key and call the ending:
    closed for V or V7 to I (i in minor), open for an ending on V, other for the rest (after Surmani and Manus,
    Alfred's Essentials of Music Theory, Book 3, and Open Music Theory, cadences). A report, never a flag: many cues
    are meant to end open."""
    chords = [sym for _, sym in (getattr(score, "_chords", None) or []) if chord_parts(sym)]
    lines = [t for t in score.tracks if not t.drums and t.notes]
    if not chords or (score.key is None and not lines):
        return None
    declared = score.key is not None
    fifths, mode = score.key if declared else estimate_key([n for t in lines for n in t.notes])
    tonic = (fifths * 7) % 12 if mode == "major" else ((fifths * 7) - 3) % 12
    tail = chords[-2:]
    romans = [_roman(c, tonic, mode) for c in tail]
    last_root = chord_parts(tail[-1])[0]
    if last_root == tonic and len(romans) == 2 and romans[0][1]:
        ending = "closed"
    elif (last_root - tonic) % 12 == 7:
        ending = "open"
    else:
        ending = "other"
    return {"key": key_name(fifths, mode), "declared": declared, "last_two": tail, "roman": [r for r, _ in romans],
            "ending": ending, "reading": "closed = V or V7 to the tonic; open = ends on V; a report of what the "
            "chords do, not an error"}


def melody_hints(score):
    """Contour and motif figures for each melodic line, with two flags (after DeSantis, Making Music, ch. 49-50).

    Calibrated on 18 public-domain tunes, where neither flag fired, against six random walks, where both fired on
    all six: leaps of a fourth or more on over a quarter of the moves, and under 65% of the notes inside a
    four-note rhythm that comes back later. Highest-note counts and step runs did not separate the two sets, so
    they are reported without a flag."""
    rows = []
    for t in score.tracks:
        ns = sorted(t.notes, key=lambda n: (n.start, -n.pitch))
        line = [n for i, n in enumerate(ns) if i == 0 or abs(n.start - ns[i - 1].start) > 1e-6]
        if t.drums or len(line) < 12 or len(line) < 0.8 * len(ns):
            continue  # drums, too short, or chords rather than a line
        p = [n.pitch for n in line]
        moves = [b - a for a, b in zip(p, p[1:]) if b != a]
        leaps = [i for i, x in enumerate(moves) if abs(x) >= 5]
        run = best = 0
        for i, x in enumerate(moves):
            run = run + 1 if abs(x) <= 2 and i and abs(moves[i - 1]) <= 2 and (x > 0) == (moves[i - 1] > 0) else int(abs(x) <= 2)
            best = max(best, run)
        durs = [round(n.dur, 3) for n in line]
        at = {}
        for i in range(len(durs) - 3):
            at.setdefault(tuple(durs[i:i + 4]), []).append(i)
        held = set()
        for starts in at.values():
            if starts[-1] - starts[0] >= 4:
                for i in starts:
                    held.update(range(i, i + 4))
        leap_share = round(len(leaps) / len(moves), 2) if moves else 0.0
        motif_share = round(len(held) / len(p), 2)
        hints = []
        if leap_share > 0.25:
            hints.append(f"{round(100 * leap_share)}% of the moves leap a fourth or more: the line sounds random; "
                         "step back after a leap, and save leaps for after a run of steps")
        if motif_share < 0.65:
            hints.append(f"only {round(100 * motif_share)}% of the notes sit in a rhythm that comes back: "
                         "build the line from one or two short motifs, repeated and varied")
        rows.append({"track": t.name or "melody", "notes": len(p), "leap_share": leap_share,
                     "unrecovered_leaps": sum(1 for i in leaps if i + 1 < len(moves) and (moves[i + 1] > 0) == (moves[i] > 0)),
                     "longest_step_run": best, "top_note_visits": sum(1 for i, v in enumerate(p) if v == max(p) and (i == 0 or p[i - 1] != v)),
                     "motif_share": motif_share, "hints": hints})
    return rows


def piano_roll_png(score, path, px_per_beat=24, px_per_semi=4):
    """Write a piano-roll PNG (stdlib zlib): one colour per track, grey bar lines; for a vision check of the notes."""
    notes = score.notes()
    if not notes:
        raise NotationError("no notes to draw")
    lo, hi = min(n.pitch for n in notes) - 2, max(n.pitch for n in notes) + 2
    bar = 4.0 * score.meter[0] / score.meter[1]
    w = min(8000, int(score.length_beats() * px_per_beat) + 2)
    h = (hi - lo + 1) * px_per_semi
    rows = [bytearray(b"\xff\xff\xff" * w) for _ in range(h)]
    b = 0.0
    while b * px_per_beat < w:
        x = int(b * px_per_beat)
        for r in rows:
            r[3 * x:3 * x + 3] = b"\xbb\xbb\xbb"
        b += bar
    cols = [b"\x1f\x5f\xbf", b"\xcf\x4f\x1f", b"\x2f\x9f\x3f", b"\x8f\x2f\xaf", b"\x9f\x7f\x0f"]
    for ti, t in enumerate(score.tracks):
        c = cols[ti % len(cols)]
        for n in t.notes:
            x0 = min(w - 1, int(n.start * px_per_beat))
            x1 = min(w, max(x0 + 1, int(n.end() * px_per_beat) - 1))
            y0 = (hi - n.pitch) * px_per_semi
            for y in range(y0, y0 + px_per_semi - 1):
                rows[y][3 * x0:3 * x1] = c * (x1 - x0)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    return {"png": str(Path(path).resolve()), "width": w, "height": h, "pitch_range": [midi_name(lo), midi_name(hi)]}


def transpose(score, semitones):
    for n in score.notes():
        n.pitch += semitones


# ---------------------------------------------------------------- built-in synth (no SoundFont needed)

def synth_wav(score, path, rate=22050, tail=1.5):
    """Small additive and plucked-string synth: a preview and a source for an AI cover, not a final sound."""
    import random
    total = score.seconds(score.length_beats()) + tail
    n_samples = int(total * rate) + 1
    buf = [0.0] * n_samples
    rng = random.Random(7)
    for tr in score.tracks:
        prog = tr.program
        kind = "drum" if tr.drums else ("pluck" if 24 <= prog <= 39 or 104 <= prog <= 108 or prog in (6, 46) else
                                        "bell" if 8 <= prog <= 15 else "wind" if 64 <= prog <= 79 else "organ")
        for n in tr.notes:
            t0 = score.seconds(n.start)
            t1 = score.seconds(n.end())
            amp = 0.25 * (n.vel / 127.0)
            i0 = int(t0 * rate)
            if kind == "drum":
                if n.pitch in (35, 36, 41, 43, 45):  # kick and toms: a falling sine thump
                    ln, f0, ph = int(0.25 * rate), (55.0 if n.pitch <= 36 else 110.0), 0.0
                    for k in range(ln):
                        if i0 + k < n_samples:
                            ph += 2 * math.pi * f0 * (1 + 2.5 * math.exp(-k / (0.01 * rate))) / rate
                            buf[i0 + k] += 2.4 * amp * math.sin(ph) * math.exp(-k / (0.07 * rate))
                    continue
                short = 0.012 if n.pitch in (42, 70, 82) else 0.06 if n.pitch in (46, 51) else 0.03
                ln, lp = int(min(8 * short, 0.4) * rate), 0.0
                for k in range(ln):
                    if i0 + k < n_samples:
                        w = rng.random() * 2 - 1
                        lp += 0.3 * (w - lp)
                        buf[i0 + k] += amp * (w - lp if short < 0.02 else w) * math.exp(-k / (short * rate))
                continue
            f = 440.0 * 2 ** ((n.pitch - 69) / 12.0)
            if n.bent():  # slides and vibrato: one pluck that glides (the string model)
                spb = score.seconds(n.start + 1) - score.seconds(n.start)
                string_note(buf, rate, i0, t1 - t0, n.pitch, n.vel, bend_curve(n, spb), rng)
                continue
            if kind == "pluck":
                period = max(2, int(rate / f))
                ring = [rng.random() * 2 - 1 for _ in range(period)]
                ln = int(min(max(t1 - t0, 0.2) + 0.3, 4.0) * rate)
                decay = 0.996 if f < 200 else 0.994
                idx = 0
                for k in range(ln):
                    j = i0 + k
                    if j >= n_samples:
                        break
                    a = ring[idx]
                    b2 = ring[(idx + 1) % period]
                    ring[idx] = decay * 0.5 * (a + b2)
                    rel = 1.0 if t0 + k / rate < t1 else math.exp(-(t0 + k / rate - t1) / 0.08)
                    buf[j] += amp * 1.6 * a * rel
                    idx = (idx + 1) % period
                continue
            harm = {"wind": [(1, 1.0), (2, 0.25), (3, 0.08)], "bell": [(1, 1.0), (2.76, 0.4), (5.4, 0.2)],
                    "organ": [(1, 1.0), (2, 0.5), (3, 0.3), (4, 0.15)]}[kind]
            att, rel_t = (0.06, 0.12) if kind == "wind" else (0.005, 0.6 if kind == "bell" else 0.05)
            ln = int(((t1 - t0) + rel_t * 3) * rate)
            w = [2 * math.pi * f * h / rate for h, _ in harm]
            g = [a for _, a in harm]
            norm = sum(g)
            for k in range(ln):
                j = i0 + k
                if j >= n_samples:
                    break
                tt = k / rate
                env = min(1.0, tt / att) if tt < t1 - t0 else math.exp(-(tt - (t1 - t0)) / rel_t)
                if kind == "bell":
                    env *= math.exp(-tt / 1.2)
                if kind == "wind":
                    env *= 1 + 0.03 * math.sin(2 * math.pi * 5 * tt)
                s = 0.0
                for wi, gi in zip(w, g):
                    s += gi * math.sin(wi * k)
                buf[j] += amp * env * s / norm
    peak = max((abs(v) for v in buf), default=0.0) or 1.0
    scale = (10 ** (-3 / 20.0)) / peak
    with wave.open(str(path), "wb") as wv:
        wv.setnchannels(1)
        wv.setsampwidth(2)
        wv.setframerate(rate)
        frames = bytearray()
        for v in buf:
            frames += struct.pack("<h", int(max(-1.0, min(1.0, v * scale)) * 32767))
        wv.writeframes(bytes(frames))
    return path


# ---------------------------------------------------------------- audio -> notes (monophonic, librosa pyin)

def notes_from_f0(times, f0, voiced, rms=None, min_note=0.06, hop=None):
    """Frames of f0 (Hz or None) -> Notes in seconds (start, dur) with MIDI pitch, merged and cleaned."""
    hop = hop or (times[1] - times[0] if len(times) > 1 else 0.01)
    pitches = []
    for f, v in zip(f0, voiced):
        pitches.append(69 + 12 * math.log2(f / 440.0) if v and f and f > 0 else None)
    k = 2  # median-smooth the pitch track over 5 frames
    sm = []
    for i in range(len(pitches)):
        win = [p for p in pitches[max(0, i - k):i + k + 1] if p is not None]
        sm.append(sorted(win)[len(win) // 2] if pitches[i] is not None and win else None)
    notes, cur, start = [], None, 0
    vals = []
    for i, p in enumerate(sm + [None]):
        r = None if p is None else int(round(p))
        if cur is not None and (r is None or abs(p - cur) > 0.7):
            # the note's own median is the anchor, so a step reached by a smooth slide still splits;
            # the new pitch must hold 3 frames (vibrato and passing frames stay in the note)
            hold = r is not None and all(sm[j] is not None and abs(sm[j] - cur) > 0.7 and abs(sm[j] - p) < 0.6
                                         for j in range(i, min(i + 3, len(sm))))
            if r is None or hold:
                dur = (i - start) * hop
                if dur >= min_note:
                    vel = 90
                    if rms is not None:
                        seg = rms[start:i]
                        if seg:
                            db = 20 * math.log10(max(sum(seg) / len(seg), 1e-6))
                            vel = int(max(30, min(120, 110 + 2 * db)))
                    pitch = int(round(sorted(vals)[len(vals) // 2]))
                    notes.append(Note(times[start], dur, pitch, vel))
                cur = None
        if cur is None and r is not None:
            cur, start, vals = p, i, [p]
        elif cur is not None and p is not None:
            vals.append(p)
            cur = sorted(vals)[len(vals) // 2]
    return notes


def score_from_seconds(notes, bpm, program=73, name="transcription"):
    sc = Score()
    sc.tempos = [(0.0, float(bpm))]
    tr = Track(name, program)
    tr.mono = True
    k = bpm / 60.0
    for n in notes:
        tr.notes.append(Note(n.start * k, n.dur * k, n.pitch, n.vel))
    sc.tracks.append(tr)
    return sc
