"""Temporário: lista as votações nominais do plenário do Senado (2023-2026) para revisar a Nota Nas Ruas."""
import json, os, sys, collections, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "robo"))
import fontes
hoje = dt.date.today().isoformat()
out = []; vistos = set(); amostra = None
for a in [2023, 2024, 2025, 2026]:
    ini = f"{a}-01-01" if a > 2023 else "2023-02-01"; fim = min(f"{a}-12-31", hoje)
    j = fontes.js(f"{fontes.LEGIS}/votacao?dataInicio={ini}&dataFim={fim}") or []
    print(a, len(j))
    for v in j:
        k = f"{v.get('codigoSessaoVotacao')}-{v.get('sequencialVotacao')}"
        if k in vistos: continue
        vistos.add(k)
        if amostra is None: amostra = {x: (str(y)[:150] if not isinstance(y, list) else "[lista]") for x, y in v.items()}
        vs = v.get("votos") or []
        if isinstance(vs, dict): vs = [vs]
        c = collections.defaultdict(lambda: [0, 0]); s = n = 0
        for x in vs:
            p = x.get("siglaPartidoParlamentar") or ""; t = x.get("siglaVotoParlamentar")
            if t == "Sim": c[p][0] += 1; s += 1
            elif t == "Não": c[p][1] += 1; n += 1
        pos = lambda p: ("S" if c[p][0] > c[p][1] else "N" if c[p][1] > c[p][0] else "=") if p in c else ""
        out.append({"id": k, "codigo": v.get("codigoVotacaoSve") or v.get("codigoVotacao"), "data": str(v.get("dataSessao"))[:10], "sigla": f"{v.get('sigla')} {v.get('numero')}/{v.get('ano')}",
                    "desc": str(v.get("descricaoVotacao") or "")[:300], "ementa": str(v.get("ementa") or "")[:250],
                    "res": v.get("resultadoVotacao"), "secreta": v.get("votacaoSecreta"), "sim": s, "nao": n,
                    "PL": pos("PL"), "PT": pos("PT"), "NOVO": pos("NOVO")})
out.sort(key=lambda x: x["data"])
os.makedirs("analise", exist_ok=True)
json.dump({"amostra": amostra, "votacoes": out}, open("analise/votacoes_senado.json", "w"), ensure_ascii=False)
print(len(out))
