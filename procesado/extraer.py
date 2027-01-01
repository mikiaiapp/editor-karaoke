#!/usr/bin/env python3
"""Convierte videoclips en canciones UltraStar (la app lo lanza con el Python del entorno de procesado).

Uso: extraer.py --entrada <carpeta de vídeos> --salida <carpeta de canciones> --local <datos> [--solo a.mp4 b.mp4] [--preparar]"""
import argparse, csv, difflib, hashlib, json, os, platform, re, shutil, subprocess, sys, time, unicodedata
from datetime import datetime
from pathlib import Path

import numpy as np

import letra



def lock(path):
    """Cerrojo entre procesos: devuelve el fichero abierto, o None si lo tiene otro."""
    handle = open(path, "a")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle

VIDEOS = {".mp4", ".mkv", ".avi", ".webm", ".mov", ".m4v"}
BPM = 300            # con 300 cada pulso de UltraStar dura 50 ms
BEAT = 15000 / BPM
RATE = 16000
INVENTED = re.compile(r"amara\.org|subt[ií]tul|suscr[ií]b|gracias por ver|^\W*(muchas )?gracias\W*$", re.I)
TOGETHER = 3         # voz «los dos»
VOLUME = -14         # sonoridad (LUFS) a la que quedan todas las canciones


def parse_args():
    here = Path(__file__).resolve().parent
    p = argparse.ArgumentParser()
    p.add_argument("--entrada", type=Path, help="carpeta con los vídeos a convertir")
    p.add_argument("--salida", type=Path, help="carpeta donde se crean las canciones UltraStar")
    p.add_argument("--local", type=Path, default=Path(os.environ.get("LOCALAPPDATA", str(here))) / "UltraStarEditorKaraoke")
    p.add_argument("--modelo", default=None, help="modelo de Whisper (large-v3 con GPU, medium sin ella)")
    p.add_argument("--idioma", default="es", help="es, en, fr... o auto")
    p.add_argument("--cpu", action="store_true")
    p.add_argument("--preparar", action="store_true", help="solo descargar los modelos")
    p.add_argument("--solo", nargs="+", help="solo estos vídeos de Nuevas")
    p.add_argument("--informes", type=Path, default=None, help="dónde dejar informes y tiempos (por defecto, dentro de --local)")
    return p.parse_args()


def clean(text):
    return re.sub(r'[<>:"/\\|?*]', "", text).strip(" .'")


def song_name(stem):
    """«Artista - Título» (también admite «Artista_Título», «_ » o «: ») y marcas (duo), (solo) o [en]."""
    duet = language = None
    found = re.search(r"\((d[uú]o|solo)\)", stem, re.I)
    if found:
        duet = found.group(1).lower() != "solo"
        stem = stem.replace(found.group(0), "")
    found = re.search(r"\[(es|en|fr|it|pt|ca|de)\]", stem, re.I)
    if found:
        language = found.group(1).lower()
        stem = stem.replace(found.group(0), "")
    stem = re.sub(r"\s*[(\[][^()\[\]]*\b(oficial|official|lyrics?|videoclip|audio|hd|4k)\b[^()\[\]]*[)\]]", "", stem, flags=re.I)
    parts = re.split(r"\s+-\s+|\s*_\s*|:\s+", stem, maxsplit=1)
    artist, title = parts if len(parts) == 2 else ("Desconocido", stem)
    artist, title = clean(artist), clean(title.replace("''", ""))
    if duet is None:
        duet = bool(re.search(r"\s(y|&|and|con|feat\.?|ft\.?)\s", artist, re.I))
    return artist, title or "Sin título", duet, language


def normal(word):
    text = unicodedata.normalize("NFD", word.lower())
    return "".join(c for c in text if c.isalnum())


def read_lyrics(path, report=None, conservar_coros=False):
    """Letra escrita a mano: una frase por línea y, en dúos, marcas [Nombre] o [ambos] al principio. Antes se limpia (encabezados de sección
    como [Estribillo], repeticiones «x2»); si se pasa `report` (un dict) se rellena con lo que se ha tocado."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = path.read_text(encoding="cp1252")
    text, info = letra.limpiar(text, conservar_coros)
    if report is not None:
        report.update(info)
    lines, singers, who = [], [], None
    for raw in text.splitlines():
        line = raw.strip()
        tag = re.match(r"\[([^\]]+)\]\s*:?", line)
        if tag:
            label = tag.group(1).strip()
            line = line[tag.end():].strip()
            if label.lower() in ("ambos", "los dos", "todos"):
                who = TOGETHER
            else:
                if label not in singers:
                    singers.append(label)
                who = min(singers.index(label) + 1, 2)
        words = [w for w in line.split() if normal(w)]
        if words:
            lines.append((who, words))
    return lines, singers[:2]


def align(lines, heard):
    """Pone tiempos a la letra escrita usando las palabras reconocidas. Devuelve frases y % de aciertos."""
    written = [(w, i) for i, (_, words) in enumerate(lines) for w in words]
    matcher = difflib.SequenceMatcher(None, [normal(w) for w, _ in written], [normal(h[2]) for h in heard], autojunk=False)
    times = [None] * len(written)
    matched = 0
    for op, a, b, c, d in matcher.get_opcodes():
        if op == "equal":
            matched += b - a
            for k in range(b - a):
                times[a + k] = heard[c + k][:2]
        elif op == "replace":
            start, end = heard[c][0], heard[d - 1][1]
            step = (end - start) / (b - a)
            for k in range(b - a):
                times[a + k] = (start + k * step, start + (k + 1) * step)
    i = 0
    while i < len(times):        # palabras que Whisper no oyó: se reparten en el hueco
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(times) and times[j] is None:
            j += 1
        before = times[i - 1][1] if i else None
        after = times[j][0] if j < len(times) else None
        if before is None:
            before = max(0.0, (after or 0.0) - 0.4 * (j - i))
        if after is None:
            after = before + 0.4 * (j - i)
        step = max(0.05, min(0.6, (after - before) / (j - i)))
        # pegadas al verso al que pertenecen
        start = after - step * (j - i) if i and written[i][1] != written[i - 1][1] else before
        start = max(before, start)
        for k in range(j - i):
            times[i + k] = (start + k * step, start + (k + 1) * step)
        i = j
    phrases = [{"who": who, "words": []} for who, _ in lines]
    for (word, line), (start, end) in zip(written, times):
        phrases[line]["words"].append([start, end, word])
    return phrases, 100 * matched / max(1, len(written))


def split_phrases(heard, pause):
    phrases, letters, previous = [], 0, None
    for start, end, word, first in heard:
        if previous is None or start - previous > pause or letters > 34 or (first and letters > 14):
            phrases.append({"who": None, "words": []})
            letters = 0
        phrases[-1]["words"].append([start, end, word])
        letters += len(word) + 1
        previous = end
    return phrases


def cluster(vectors):
    """Reparte vectores unitarios en dos grupos. Devuelve grupo y margen (cuanto menor, más dudoso)."""
    sim = vectors @ vectors.T
    a, b = np.unravel_index(np.argmin(sim), sim.shape)
    centres = vectors[[a, b]].copy()
    for _ in range(30):
        scores = vectors @ centres.T
        group = scores.argmax(axis=1)
        for g in (0, 1):
            if (group == g).any():
                mean = vectors[group == g].mean(axis=0)
                centres[g] = mean / (np.linalg.norm(mean) + 1e-9)
    return group, np.abs(scores[:, 0] - scores[:, 1])


def whole_sentences(phrases):
    """Una frase partida por una pausa corta la canta una sola persona: gana la voz que más dura."""
    groups = []
    for p in phrases:
        last = groups[-1][-1]["words"][-1] if groups else None
        if last and not last[2].rstrip().endswith((".", ",", ";", ":", "!", "?")) and p["words"][0][0] - last[1] < 0.8:
            groups[-1].append(p)
        else:
            groups.append([p])
    for group in groups:
        spent = {}
        for p in group:
            spent[p["who"]] = spent.get(p["who"], 0) + p["words"][-1][1] - p["words"][0][0]
        winner = max(spent, key=spent.get)
        for p in group:
            p["who"] = winner


def find_voices(phrases, samples, device, models):
    """Asigna cada frase a la voz 1, la 2 o ambas según el timbre y la altura."""
    import torch
    from speechbrain.inference.speaker import EncoderClassifier
    from speechbrain.utils.fetching import LocalStrategy
    encoder = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb", savedir=str(models / "ecapa"),
                                             run_opts={"device": device}, local_strategy=LocalStrategy.COPY)
    vectors, heights, usable = [], [], []
    for i, phrase in enumerate(phrases):
        start, end = phrase["words"][0][0], phrase["words"][-1][1]
        piece = samples[int(start * RATE):int(end * RATE)]
        if len(piece) < RATE:
            continue
        with torch.no_grad():
            vector = encoder.encode_batch(torch.from_numpy(piece.copy()).unsqueeze(0))[0, 0].cpu().numpy()
        tones = [t for t in (pitch(samples[k:k + 1024]) for k in range(int(start * RATE), int(end * RATE) - 1024, 800)) if t is not None]
        vectors.append(vector / np.linalg.norm(vector))
        heights.append(float(np.median(tones)) if tones else np.nan)
        usable.append(i)
    if len(usable) < 4:
        return None
    heights = np.array(heights)
    heights[np.isnan(heights)] = np.nanmedian(heights) if not np.isnan(heights).all() else 0
    vectors = np.array(vectors)
    features = np.hstack([vectors - vectors.mean(axis=0), ((heights - np.median(heights)) / 12)[:, None]])
    features /= np.linalg.norm(features, axis=1, keepdims=True) + 1e-9
    group, margin = cluster(features)
    if min((group == 0).sum(), (group == 1).sum()) < max(2, 0.15 * len(group)):
        return None
    for g, i, m in zip(group, usable, margin):
        phrases[i]["who"] = TOGETHER if m < 0.12 else int(g)
    # las frases demasiado cortas heredan la voz de la anterior (o de la siguiente)
    for order in (range(len(phrases)), reversed(range(len(phrases)))):
        last = None
        for i in order:
            if phrases[i]["who"] is None:
                phrases[i]["who"] = last
            last = phrases[i]["who"]
    whole_sentences(phrases)
    # voz 1: la primera que canta sola
    first = next((p["who"] for p in phrases if p["who"] != TOGETHER), 0)
    mean = [float(np.mean(heights[group == g])) for g in (first, 1 - first)]
    for p in phrases:
        if p["who"] != TOGETHER:
            p["who"] = 1 if p["who"] == first else 2
    if abs(mean[0] - mean[1]) < 2:
        return ["Voz 1", "Voz 2"]
    return ["Voz aguda", "Voz grave"] if mean[0] > mean[1] else ["Voz grave", "Voz aguda"]


def pitch(frame):
    size = len(frame)
    frame = frame - frame.mean()
    if size < 1024 or np.sqrt(np.mean(frame ** 2)) < 0.01:
        return None
    low, high = RATE // 800, RATE // 75
    spectrum = np.fft.rfft(frame, 2 * size)
    auto = np.fft.irfft(spectrum * np.conj(spectrum))[:high + 1]
    auto = auto / auto[0]
    best = low + int(np.argmax(auto[low:high]))
    if auto[best] < 0.35:
        return None
    # El primer pico casi tan alto como el mejor evita saltar a la octava de abajo
    for lag in range(low + 1, best):
        if auto[lag] > 0.85 * auto[best] and auto[lag] >= auto[lag - 1] and auto[lag] >= auto[lag + 1]:
            best = lag
            break
    return 12 * np.log2(RATE / best / 261.6256)


def build_notes(phrases, samples, language):
    import pyphen
    code = {"es": "es_ES", "en": "en_US", "fr": "fr_FR", "it": "it_IT", "pt": "pt_PT", "ca": "ca", "de": "de_DE"}.get(language, "es_ES")
    hyphen = pyphen.Pyphen(lang=code, left=1, right=1)

    def tone(start, end):
        a = int(start * RATE)
        found = [pitch(samples[i:i + 1024]) for i in range(a, max(a + 1, int(end * RATE) - 512), 160)]
        found = [p for p in found if p is not None]
        return int(round(float(np.median(found)))) if found else None

    notes = []
    for number, phrase in enumerate(phrases):
        for start, end, word in phrase["words"]:
            parts = hyphen.inserted(word).split("-")
            total = sum(len(p) for p in parts)
            at = start
            for i, part in enumerate(parts):
                until = at + (end - start) * len(part) / total
                notes.append({"a": at, "b": until, "text": part + (" " if i == len(parts) - 1 else ""),
                              "tone": tone(at, until), "line": number, "who": phrase["who"]})
                at = until
    # Las notas sin tono toman el de la vecina; los saltos de octava se acercan a las de su misma voz
    last = next((n["tone"] for n in notes if n["tone"] is not None), 0)
    for n in notes:
        n["tone"] = last if n["tone"] is None else n["tone"]
        last = n["tone"]
    for who in {n["who"] for n in notes}:
        own = [n for n in notes if n["who"] == who]
        tones = [n["tone"] for n in own]
        for i, n in enumerate(own):
            around = float(np.median(tones[max(0, i - 4):i + 5]))
            while n["tone"] - around > 7: n["tone"] -= 12
            while around - n["tone"] > 7: n["tone"] += 12
    return notes


def ultrastar(headers, notes, singers):
    """Texto del fichero. Con dos cantantes, un bloque P1 y otro P2; lo cantado a la vez va en los dos."""
    gap = int(min(n["a"] for n in notes) * 1000)
    out = [f"#{k}:{v}" for k, v in headers]
    if singers:
        out += [f"#DUETSINGERP1:{singers[0]}", f"#DUETSINGERP2:{singers[1]}"]
    out += [f"#BPM:{BPM}", f"#GAP:{gap}"]
    for voice in ([1, 2] if singers else [None]):
        if voice:
            out.append(f"P{voice}")
        own = sorted((n for n in notes if voice is None or n["who"] in (voice, TOGETHER)), key=lambda n: n["a"])
        end, line = None, None
        for n in own:
            begin = int(round((n["a"] * 1000 - gap) / BEAT))
            if end is not None:
                begin = max(begin, end)
                if n["line"] != line:
                    out.append(f"- {end}")
            length = max(1, int(round((n["b"] * 1000 - gap) / BEAT)) - begin - 1)
            out.append(f": {begin} {length} {n['tone']} {n['text']}")
            end, line = begin + length, n["line"]
    out.append("E")
    return "\n".join(out) + "\n"


def loudness(samples, a, b):
    piece = samples[int(a * RATE):int(b * RATE)]
    return 20 * np.log10(np.sqrt(np.mean(piece ** 2)) + 1e-9) if len(piece) else -200.0


def volume_filter(ffmpeg, path):
    """Filtro de ffmpeg que iguala la sonoridad sin que los picos saturen."""
    log = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, encoding="utf-8", errors="replace", check=True).stderr
    measured = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
    gain = max(-12.0, min(15.0, VOLUME - measured)) if measured > -60 else 0.0
    return f"volume={gain:.1f}dB,alimiter=limit=0.89:level=false:latency=1"


def windows_dlls():
    """Whisper necesita las librerías de la gráfica que vienen con torch y con los paquetes nvidia-*."""
    if os.name != "nt":
        return
    site = Path(sys.prefix) / "Lib" / "site-packages"
    for folder in [site / "torch" / "lib", *site.glob("nvidia/*/bin")]:
        if folder.is_dir():
            os.add_dll_directory(str(folder))
            os.environ["PATH"] = f"{folder}{os.pathsep}{os.environ['PATH']}"


class Tools:
    def __init__(self, args):
        windows_dlls()
        import imageio_ffmpeg, torch
        self.args = args
        self.ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        self.device = "cuda" if torch.cuda.is_available() and not args.cpu else "cpu"
        self.gpu = torch.cuda.get_device_name(0) if self.device == "cuda" else "sin GPU"
        self.model_name = args.modelo or ("large-v3" if self.device == "cuda" else "medium")
        self.models = args.local / "modelos"
        self.whisper = self.separator = None

    def download(self):
        from demucs.pretrained import get_model
        from faster_whisper import download_model
        from huggingface_hub import snapshot_download
        print(f"Descargando los modelos ({self.gpu})...")
        get_model("htdemucs_ft" if self.device == "cuda" else "htdemucs")
        download_model(self.model_name, cache_dir=str(self.models / "whisper"))
        snapshot_download("speechbrain/spkrec-ecapa-voxceleb")

    def ff(self, *a):
        subprocess.run([self.ffmpeg, "-v", "error", "-y", *map(str, a)], check=True)

    def separate(self, wav, vocals, rest):
        import soundfile, torch
        from demucs.apply import apply_model
        from demucs.pretrained import get_model
        if self.separator is None:
            self.separator = get_model("htdemucs_ft" if self.device == "cuda" else "htdemucs")
        data, rate = soundfile.read(wav, dtype="float32", always_2d=True)
        mix = torch.from_numpy(data.T.copy())
        ref = mix.mean(0)
        mean, std = ref.mean(), ref.std() + 1e-8
        stems = apply_model(self.separator, ((mix - mean) / std)[None], device=self.device, split=True,
                            overlap=0.25, progress=True)[0]
        stems = stems * std + mean
        voice = stems[self.separator.sources.index("vocals")]
        soundfile.write(vocals, voice.T.cpu().numpy().clip(-1, 1), rate)
        soundfile.write(rest, (mix - voice.cpu()).T.numpy().clip(-1, 1), rate)
        if self.device == "cuda":
            torch.cuda.empty_cache()

    def transcribe(self, speech, samples, language):
        from faster_whisper import WhisperModel
        if self.whisper is None:
            import ctranslate2
            # las gráficas antiguas (serie GTX 10) no admiten media precisión: se usa lo mejor que soporten
            supported = ctranslate2.get_supported_compute_types(self.device)
            kind = next((k for k in ("int8_float16", "int8_float32", "int8") if k in supported), "default")
            print(f"   Whisper {self.model_name} en {self.device} ({kind})")
            self.whisper = WhisperModel(self.model_name, device=self.device, download_root=str(self.models / "whisper"),
                                        compute_type=kind)

        def listen(lang, **extra):
            segments, info = self.whisper.transcribe(str(speech), language=lang, word_timestamps=True, beam_size=5,
                                                     condition_on_previous_text=False, **extra)
            found = []
            for s in segments:
                print(f"\r   letra: {s.end:.0f} s", end="", flush=True)
                if INVENTED.search(s.text):
                    continue
                for i, w in enumerate(s.words or []):
                    if w.word.strip() and loudness(samples, w.start, max(w.end, w.start + 0.1)) > -45:
                        found.append((w.start, w.end, w.word.strip(), i == 0))
            return found, info

        words, info = listen(language)
        language = language or info.language
        # Whisper se salta tramos cantados: los huecos con voz se escuchan otra vez por separado
        edges = [0.0] + [t for w in words for t in w[:2]] + [len(samples) / RATE]
        for a, b in list(zip(edges[::2], edges[1::2])):
            if b - a > 6 and loudness(samples, a, b) > -38:
                again = listen(language, clip_timestamps=[a, b])[0]
                words += [w for w in again if w[0] >= a - 0.1 and w[1] <= b + 0.1]
        print()
        words.sort()
        return words, language


def trim(words, samples):
    """Recorta las palabras que Whisper alarga más allá de donde se deja de cantar."""
    out = []
    for i, (start, end, word, first) in enumerate(words):
        if i + 1 < len(words):
            end = min(end, words[i + 1][0])
        while end - start > 0.3 and loudness(samples, end - 0.1, end) < -40:
            end -= 0.1
        out.append((start, max(end, start + 0.08), word, first))
    return out


def free_folder(root, name):
    folder, n = root / name, 1
    while folder.exists():
        folder = root / (f"{name} (PC)" if n == 1 else f"{name} (PC {n})")
        n += 1
    return folder


def process(video, tools):
    import soundfile
    args = tools.args
    artist, title, duet, language = song_name(video.stem)
    language = language or (None if args.idioma == "auto" else args.idioma)
    name = f"{artist} - {title}"
    key = hashlib.sha1(f"{video.name}|{video.stat().st_size}".encode()).hexdigest()[:12]
    work = args.local / "trabajo" / key
    out = work / "salida"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    times, start = {}, time.time()

    def lap(label, since):
        times[label] = round(time.time() - since)
        return time.time()

    ext = video.suffix.lower()
    local = work / f"video{ext}"
    shutil.copyfile(video, local)
    wav, vocals, rest, speech = (work / n for n in ("audio.wav", "vocals.wav", "instrumental.wav", "voz16k.wav"))
    tools.ff("-i", local, "-vn", "-ac", "2", "-ar", "44100", wav)
    at = lap("copiar", start)

    print(" 1/4 separando la voz")
    mark, spent = work / "separar.seg", None
    if mark.exists() and vocals.exists() and rest.exists():
        spent = int(mark.read_text())
        print("   ya estaba separada de un intento anterior")
    else:
        tools.separate(wav, work / "v.tmp.wav", work / "i.tmp.wav")
        (work / "v.tmp.wav").replace(vocals)
        (work / "i.tmp.wav").replace(rest)
        mark.write_text(str(round(time.time() - at)))
    tools.ff("-i", vocals, "-ac", "1", "-ar", RATE, speech)
    samples = soundfile.read(speech, dtype="float32")[0]
    at = lap("separar", at)
    if spent is not None:
        times["separar"] = spent
        start -= spent

    print(" 2/4 transcribiendo la letra")
    heard, language = tools.transcribe(speech, samples, language)
    lyrics_file = video.with_name(video.stem + ".letra.txt")
    cleaned = {}
    lines, tags = read_lyrics(lyrics_file, cleaned) if lyrics_file.exists() else ([], [])
    if lines:
        print(f"   letra escrita: {len(lines)} frases" + (f", {len(cleaned['secciones'])} encabezados de sección quitados" if cleaned.get("secciones") else "")
              + (f", {cleaned['repeticiones']} repeticiones (x2) expandidas" if cleaned.get("repeticiones") else ""))
    if not heard:
        raise RuntimeError("no se ha reconocido ninguna letra")
    heard = trim(heard, samples)
    match = None
    if lines:
        phrases, match = align(lines, heard)
        duet = len(tags) == 2 or (duet and not tags)
    else:
        phrases = split_phrases(heard, 0.45 if duet else 0.7)
    at = lap("transcribir", at)

    print(" 3/4 " + ("identificando las voces" if duet else "sacando el tono"))
    singers = None
    if duet:
        if len(tags) == 2:
            singers = tags
            last = 1
            for p in phrases:
                last = p["who"] = p["who"] or last
        else:
            singers = find_voices(phrases, samples, tools.device, tools.models)
            if not singers:
                print("   no se distinguen dos voces: queda como canción de una voz")
    if not singers:
        for p in phrases:
            p["who"] = None
    notes = build_notes(phrases, samples, language)
    at = lap("voces_y_tono", at)

    print(" 4/4 creando la carpeta")
    level = volume_filter(tools.ffmpeg, wav)     # la misma ganancia para la canción y su instrumental
    tools.ff("-i", wav, "-af", level, "-b:a", "192k", out / f"{name}.mp3")
    tools.ff("-i", rest, "-af", level, "-b:a", "192k", out / f"{name} [INSTR].mp3")
    length = len(samples) / RATE
    tools.ff("-ss", f"{length * 0.2:.0f}", "-i", local, "-frames:v", "1",
             "-vf", "crop=min(iw\\,ih):min(iw\\,ih),scale=500:500", out / f"{name} [CO].jpg")
    shutil.copyfile(local, out / f"{name}{ext}")
    headers = [("TITLE", title), ("ARTIST", artist),
               ("LANGUAGE", {"es": "Español", "en": "English"}.get(language, language)),
               ("MP3", f"{name}.mp3"), ("INSTRUMENTAL", f"{name} [INSTR].mp3"), ("VIDEO", f"{name}{ext}"),
               ("COVER", f"{name} [CO].jpg"), ("CREATOR", "UltraStar Editor Karaoke")]
    (out / f"{name}.txt").write_text(ultrastar(headers, notes, singers), encoding="utf-8")

    final = free_folder(args.salida, name)
    partial = args.salida / (final.name + ".copiando")
    shutil.rmtree(partial, ignore_errors=True)
    shutil.copytree(out, partial, copy_function=shutil.copyfile)
    partial.rename(final)
    lap("guardar", at)
    times["total"] = round(time.time() - start)

    # informe para revisar y tiempos
    tool_dir = args.informes
    (tool_dir / "informes").mkdir(exist_ok=True)
    report = [f"{name}  ->  {final.name}",
              f"Letra: {'escrita, coincidencia %.0f %%' % match if match is not None else 'reconocida automáticamente'}",
              f"Voces: {', '.join(singers) if singers else 'una'}", ""]
    for p in phrases:
        t = p["words"][0][0]
        who = "" if not singers else f"[{'ambos' if p['who'] == TOGETHER else singers[p['who'] - 1]}] "
        report.append(f"{int(t // 60)}:{int(t % 60):02d}  {who}" + " ".join(w[2] for w in p["words"]))
    (tool_dir / "informes" / f"{name}.txt").write_text("\n".join(report) + "\n", encoding="utf-8-sig")
    columns = ["copiar", "separar", "transcribir", "voces_y_tono", "guardar", "total"]
    log = tool_dir / "tiempos.csv"
    new = not log.exists()
    with log.open("a", newline="", encoding="utf-8-sig" if new else "utf-8") as f:
        w = csv.writer(f, delimiter=";")
        if new:
            w.writerow(["fecha", "equipo", "gpu", "modelo", "cancion", "duracion_s", "silabas"] + columns)
        w.writerow([datetime.now().strftime("%d/%m/%Y %H:%M"), platform.node(), tools.gpu, tools.model_name, name,
                    round(length), len(notes)] + [times[c] for c in columns])
    done = video.parent / "procesadas"
    done.mkdir(exist_ok=True)
    for f in (video, lyrics_file):
        if f.exists():
            target = done / f.name
            if target.exists():
                target = done / f"{f.stem} {datetime.now():%Y%m%d%H%M%S}{f.suffix}"
            shutil.move(str(f), str(target))
    shutil.rmtree(work, ignore_errors=True)
    print(f"##CARPETA {final.name}")
    print(f" HECHO en {times['total'] // 60} min {times['total'] % 60} s: {final.name}")
    return f"{final.name} ({times['total'] // 60} min {times['total'] % 60} s)"


def notify(tools_dir, status, video, detail=""):
    """Deja un aviso en Nuevas\\herramientas\\avisos para que el bot de Telegram lo cuente (el NAS lo recoge y lo mueve a enviados)."""
    try:
        folder = tools_dir / "avisos"
        folder.mkdir(exist_ok=True)
        data = {"estado": status, "video": video, "detalle": detail, "fecha": datetime.now().isoformat(timespec="seconds")}
        (folder / f"{datetime.now():%Y%m%d%H%M%S%f}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def main():
    args = parse_args()
    args.informes = args.informes or (args.local / "informes")
    args.informes.mkdir(parents=True, exist_ok=True)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    if args.preparar:
        Tools(args).download()
        return 0
    news = args.entrada
    args.local.mkdir(parents=True, exist_ok=True)
    busy = lock(args.local / "extraer.lock")
    if not busy:
        print("Ya hay una extracción en marcha (quizá la automática).")
        return 2
    videos = sorted(f for f in news.iterdir() if f.is_file() and f.suffix.lower() in VIDEOS
                    and (not args.solo or f.name in args.solo))
    if not videos:
        print(f"No hay vídeos en {news}")
        return 0
    tools = Tools(args)
    print(f"{len(videos)} vídeo(s) · {tools.gpu} · Whisper {tools.model_name}")
    failed = 0
    for video in videos:
        print(f"\n== {video.name}")
        try:
            detail = process(video, tools)
            notify(args.informes, "ok", video.name, detail or "")
        except Exception as error:
            import traceback
            traceback.print_exc()
            print(f" ERROR: {error}. El vídeo se queda en Nuevas.")
            notify(args.informes, "error", video.name, str(error)[:300])
            failed += 1
    print(f"\nTerminado: {len(videos) - failed} bien, {failed} con error")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
