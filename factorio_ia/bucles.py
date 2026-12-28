"""Detecta cuándo un modelo se repite. Mira solo el final del texto, así que sirve mientras escribe."""
import re
from collections import Counter

PEGADAS = re.compile(r'\}\s*\{\s*"action"\s*:')      # una acción escrita justo detrás de otra
DUDAS = re.compile(r"\breconsider\b|\bre-?think\b|\bactually,? (?:wait|no|hold|let me|you know|i)\b|\bwait\b[,.—-]|\bhold on\b|\bfinal decision\b|\bon second thought|\blet me (?:make a decision|finalize)", re.I)
VUELTAS = 15                                         # cambios de opinión en 6000 letras: Qwen 15 de 595 turnos, Bonsai 8 de 90, Muse ninguno
# Lo que escribe un modelo cuando cree que las herramientas se equivocan: con una frase clara basta; de las vagas hacen falta varias.
CLARA = re.compile(r"[^.\n]*\b(?:contradict\w*|inconsisten(?:t|cy|cies)|discrepanc\w*|a (?:tool )?bug|buggy|misleading|report_issue)\b[^.\n]*", re.I)
VAGA = re.compile(r"[^.\n]*\b(?:that's (?:odd|strange|weird)|(?:oddly|strangely|weirdly)|(?:doesn't|does not) (?:match|make sense)|confusing)\b[^.\n]*", re.I)
TOPE = 8                                             # Qwen no lo hizo nunca en 755 turnos; Muse, atascado, 65, 142 y 179 veces

def notas(texto, n=2500):
    """Lo que merece la pena conservar de un pensamiento cortado: si se puso a encadenar acciones, lo de antes y la primera."""
    if len(PEGADAS.findall(texto)) >= TOPE: texto = texto[:PEGADAS.search(texto).start() + 1]
    return texto[-n:]

def sospechas(texto):
    """Frases en las que duda de lo que dicen las herramientas, o [] si no hay bastante para avisar."""
    c, v = ([m[0].strip()[:300] for m in P.finditer(texto)] for P in (CLARA, VAGA))
    return list(dict.fromkeys(c + v))[:12] if c or len(v) >= 3 else []

def en_bucle(texto):
    """Devuelve el motivo si está en bucle, o None."""
    cola = texto[-6000:]
    # 0) En vez de decidir una acción, escribe una detrás de otra, como si jugara sin esperar respuesta.
    if (n := len(PEGADAS.findall(cola))) >= TOPE: return f"encadena {n + 1} acciones sin esperar respuesta"
    # 1) El mismo trozo pegado muchas veces seguidas ("la la la", o un párrafo idéntico en cadena).
    m = re.search(r"(.{4,600}?)\1{5,}\s*\S{0,40}$", cola[-4200:], re.S)
    if m and re.search(r"\w", m[1]):
        return f"repite seguido: {m[1].strip()[:60]!r}"
    # 2) La misma frase larga una y otra vez, aunque haya otras en medio. Con los números iguales basta con 6;
    #    si solo cambia el número puede ser una lista ("Furnace 0:...", "Furnace 1:..."), así que se exige el doble.
    trozos = re.split(r"[.!?\n]+|(?<=\})\s*(?=\{)", cola)          # un JSON pegado a otro también separa
    for quita, tope in ((r"[\W_]+", 6), (r"[\W\d_]+", 14)):
        frases = [f for f in (re.sub(quita, " ", t).strip().lower() for t in trozos) if len(f) >= 30]
        if frases:
            f, n = Counter(frases).most_common(1)[0]
            if n >= tope:
                return f"misma frase {n} veces: {f[:60]!r}"
    # 3) No repite frases, pero cambia de opinión sin parar: lo que ya ha pensado basta para decidir.
    if (n := len(DUDAS.findall(cola))) >= VUELTAS: return f"cambia de opinión {n} veces"
    return None

if __name__ == "__main__":
    import json, pathlib, sys, time
    sys.stdout.reconfigure(encoding="utf-8")
    base = "Wait, the player cannot place iron plates onto the belt directly. They have to use a splitter for that. "
    malos = {"parrafo en cadena": base * 8, "palabra": "iron plate " * 40,
             "intercalada": "".join(f"So we need to use an assembling machine for the gears. Idea {i} about layer {'abcdefgh'[i]} differs here a bit. " for i in range(8)),
             "numerada": "".join(f"Attempt {i}: let me reconsider the layout of the belts again.\n" for i in range(16))}
    buenos = {"tabla": "| --- | --- | --- | --- | --- | --- | --- | --- |\n" * 3, "tres veces": base * 3, "separador": "=" * 300,
              "lista de hornos (corte injusto real)": "".join(f"- Furnace {i % 4}: North lane: Iron-ore, South lane: Coal.\n" + ("Wait, inserters connect with the adjacent layer.\n" if i % 4 == 3 else "") for i in range(12))}
    # Textos reales: respuestas válidas y sus JSON, donde se repiten campos sin ser un bucle.
    for p in pathlib.Path("resultados").glob("qwen.json"):
        for r in json.load(open(p, encoding="utf-8")):
            for i, h in enumerate(r["historial"]): buenos[f"qwen {r['reto']} {r['rep']}.{i}"] = h["respuesta"] + json.dumps(h["diseno"], indent=1)
    t = time.time()
    fallos = [k for k, v in malos.items() if not en_bucle(v)] + [f"{k}: {en_bucle(v)}" for k, v in buenos.items() if en_bucle(v)]
    print(len(malos), "bucles,", len(buenos), "textos normales; fallos:", fallos, f"{(time.time()-t)*1000/len(malos|buenos):.1f} ms por texto")
