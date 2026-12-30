"""El modelo juega: mira, decide y actúa hasta que se acaban los turnos. Tras cada informe sigue con el contexto limpio."""
import json, time
from .acciones import ACCIONES, INFORMAN, SISTEMA
from .config import RESULTADOS
from .bucles import sospechas
from .herramientas import accion, guarda_sospecha

SEGUIDAS = 12      # consultas gratis sin hacer nada entre medias; a partir de ahí gastan, para que un modelo atascado no pregunte para siempre
INICIO = "Take a look at the base, decide what comes next and try to move it forward. "

def _recuerda(p, tope=1200):
    """El final de lo que pensó en un turno, para que lo vea en los siguientes. Sin esto, algunos modelos creen que antes no pensaban y dejan de hacerlo."""
    p = (p or "").strip()
    return {"reasoning_content": p if len(p) <= tope else "..." + p[-tope:]} if p else {}

def _quedan(n):
    """Cuántas acciones le quedan, contando la que va a mandar ahora."""
    if n == 1: return "\n(LAST ACTION: your next reply is the last one. Send answer now; anything else could not be finished or checked.)"
    return f"\n({n} actions left: {n - 1} to play and the last one for answer" + (". Finish what you have started and keep the last one for answer.)" if n <= 6 else ".)")

def juega(J, M, turnos, nombre, di=print):
    """J: Partida, M: Modelo. Devuelve la lista de jugadas."""
    todo, informes, notas, tok, ia, dudas, cortes = [], [], [], 0, 0.0, 0, 0; RESULTADOS.mkdir(exist_ok=True); f = RESULTADOS / f"{nombre}.json"
    def empieza(quedan):
        t = INICIO + f"You have {quedan} actions in total; each reply that does something in the game uses one, answer included. Looking things up is free ({', '.join(k for k in ACCIONES if k in INFORMAN)}): ask instead of guessing. "
        if informes: t += "The user is away and wants you to keep playing: choose the next goal, different from what is already done. Your earlier reports: " + " || ".join(informes[-3:]) + "\n"
        if notas: t += "Your notes: " + " || ".join(notas[-3:]) + "\n"
        return [{"role": "system", "content": SISTEMA}, {"role": "user", "content": t + "Current state:\n" + J.estado()}]
    msgs = empieza(turnos); gastadas = seguidas = libres = 0
    while gastadas < turnos:
        i = len(todo); quedan = turnos - gastadas - 1
        t0 = time.time(); m, u = M.pregunta(msgs); ia += time.time() - t0; tok += u.get("completion_tokens") or 0; fallo = None
        a = accion(m); mira = bool(a) and a["action"] in INFORMAN; gratis = mira and seguidas < SEGUIDAS
        seguidas = seguidas + 1 if mira else 0; libres += gratis
        if gratis: quedan += 1
        else: gastadas += 1
        if not a: res, a = "Invalid action. Send exactly one JSON action, for example {\"action\":\"status\"}.", {"action": "?"}
        else:
            if a["action"] == "answer" and not quedan: J.avisado = True      # último turno: el informe sale ya, con lo que haya comprobado el programa
            try: res = J.ejecuta(a)
            except Exception as e:
                fallo = f"{type(e).__name__}: {str(e)[:400]}"; res = f"TOOL ERROR (the program failed, not you): {fallo}"
                try: J.pausa()
                except Exception: pass
            if "TOOL ERROR" in res: fallo = fallo or res[:400]
        todo.append({"accion": a, "pensado": m["reasoning_content"], "resultado": res, "tokens": u, "fallo": fallo}); f.write_text(json.dumps(todo, ensure_ascii=False, indent=1), encoding="utf-8")
        di(f"[{i+1}] {json.dumps(a, ensure_ascii=False)[:1500]}\n    -> {res[:600]!r}  ({u.get('completion_tokens')} tok, contexto {u.get('prompt_tokens')}, {time.time()-t0:.0f}s)")
        if (s := sospechas(m["reasoning_content"] or "")) or a["action"] == "report_issue":
            dudas += 1; guarda_sospecha(nombre, i + 1, s, todo); di("    (aviso guardado: " + (s[0] if s else str(a.get("problem")))[:200] + ")")
        # lo que interrumpe al modelo también se guarda, con lo que estaba pensando: suele señalar un mensaje que no se entiende
        c = [("corte", u.get("corte") or ("daba vueltas" if u.get("cortes_por_bucle") else None)), ("sin espacio", "se quedó sin tokens antes de terminar" if u.get("fin") == "length" else None), ("respuesta no válida", (m.get("content") or "(vacía)")[:300] if a["action"] == "?" else None), ("fallo", fallo)]
        for tipo, por in c:
            if por: cortes += 1; guarda_sospecha(nombre, i + 1, [por], todo, tipo); di(f"    ({tipo} guardado: {por[:200]})")
        if a["action"] == "note": notas.append(a["text"])
        if a["action"] == "answer" and not res:
            informes.append(a["text"])
            if quedan < 6: break
            msgs = empieza(quedan); continue
        msgs += [{"role": "assistant", "content": json.dumps(a, ensure_ascii=False), **_recuerda(m["reasoning_content"])}, {"role": "user", "content": "Result: " + res + _quedan(quedan) + (f"\n({SEGUIDAS} look-ups in a row: the next ones use up actions until you do something in the game.)" if gratis and seguidas == SEGUIDAS else "")}]
        if sum(len(x["content"]) + len(x.get("reasoning_content", "")) for x in msgs) > 90000: msgs = [msgs[0], {"role": "user", "content": "Summary of your last moves: " + " | ".join(json.dumps(x["accion"], ensure_ascii=False)[:160] + " -> " + x["resultado"].split("\n")[0][:140] for x in todo[-14:]) + "\nCurrent state:\n" + J.estado() + _quedan(quedan)}]
    di(f"FIN: {len(todo)} turnos ({libres} consultas gratis), {tok} tokens, IA {ia:.0f}s, {sum(bool(x['fallo']) for x in todo)} errores de las herramientas" + (f"\nAVISOS: {dudas} turnos con sospechas sobre las herramientas, guardados en resultados/avisos.jsonl" if dudas else "") + (f"\nCORTES: {cortes} veces se cortó o falló un turno; míralos con: python ia.py avisos" if cortes else "")); return todo
