"""Foto, contato e minibio de cada senador, só com dados oficiais do Senado.

Fontes:
- Dados Abertos do Senado (legis.senado.leg.br/dadosabertos/senador/{id}.json): nome completo, sexo, nascimento,
  naturalidade, gabinete, telefones e e-mail.
- Página oficial do senador (www25.senado.leg.br/web/senadores/senador/-/perfil/{id}): nome civil, escritório de apoio
  e a seção "Biografia" (histórico acadêmico, profissões e mandatos, inclusive fora do Senado).
- Foto oficial (legis.senado.leg.br/senadores/fotos-oficiais/{id}), guardada em tamanho leve em saida/f/{id}.jpg.

O Senado não publica as redes sociais pessoais dos senadores, então elas não aparecem. Se um dado falta, fica de fora.
Se a coleta de alguém falhar, o robô reaproveita o que já estava publicado; se nem isso existir, a ficha mostra as iniciais.
"""
import concurrent.futures as cf
import html as H
import io
import json
import os
import re
import time

import requests

LEGIS = "https://legis.senado.leg.br/dadosabertos"
PERFIL = "https://www25.senado.leg.br/web/senadores/senador/-/perfil/"
S = requests.Session()
S.headers.update({"User-Agent": "PlacarDoSenado/1.0 (+https://github.com/mateuszani/rankingdadireitaplacardosenado)"})
MINUSC = {"da", "de", "do", "das", "dos", "e"}


def _get(url, js=False, tent=5):
    for k in range(tent):
        try:
            r = S.get(url, timeout=60, headers={"Accept": "application/json"} if js else {"User-Agent": "Mozilla/5.0 (compatible; PlacarDoSenado/1.0)"})
            if r.status_code == 200:
                return r.json() if js else r.text
            if r.status_code == 404:
                return None
        except Exception:
            pass
        time.sleep(3 * (k + 1))  # servidor ocupado (429) ou fora do ar: espera e tenta de novo
    return None


def _lista(x):
    return x if isinstance(x, list) else ([x] if x else [])


def nome_proprio(s):
    s = str(s or "").strip()
    if s != s.upper():
        return s
    return " ".join(w.lower() if (k and w.lower() in MINUSC) else w[:1].upper() + w[1:].lower() for k, w in enumerate(s.split()))


UFS = set("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split())


def caixa(s):
    """Texto todo em maiúsculas vira caixa normal (UF, siglas com ponto e números ficam como estão)."""
    s = str(s or "").strip()
    if s != s.upper():
        return s
    out = []
    for k, w in enumerate(s.split()):
        nu = re.sub(r"[^A-Za-zÀ-ÿ]", "", w)
        if nu in UFS or any(c.isdigit() for c in w) or (len(nu) <= 4 and "(" in w):
            out.append(w)
        elif k and w.lower() in MINUSC:
            out.append(w.lower())
        else:
            out.append(w[:1] + w[1:].lower())
    return " ".join(out)


def _linhas(seg):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", seg)
    t = H.unescape(re.sub(r"<[^>]+>", "\n", t))
    return [ln.strip() for ln in t.split("\n") if ln.strip()]


def ler_perfil(h):
    out = {}
    i = h.find("Dados Pessoais")
    if i > 0:
        ls = _linhas(h[i:i + 6000])
        for k, ln in enumerate(ls[:-1]):
            if ln == "Nome civil:":
                out["nc"] = nome_proprio(ls[k + 1])
            elif ln == "Escritório de apoio:":
                v = ls[k + 1].rstrip(".")
                if not v.endswith(":"):
                    out["esc_apoio"] = caixa(v)
    j = h.find('id="accordion-biografia"')
    if j > 0:
        ls = _linhas(h[j:j + 8000])
        seg = h[j:j + 8000]
        k = seg.find("Histórico Acadêmico")
        if k >= 0:
            fim = min([x for x in (seg.find("Profissões", k), seg.find("Mandatos", k)) if x > 0] or [len(seg)])
            cur = []
            for tr in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", seg[k:fim]):
                cel = [H.unescape(re.sub(r"<[^>]+>", " ", c)).strip() for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", tr)]
                cel = [re.sub(r"\s+", " ", c) for c in cel]
                if len(cel) >= 3 and re.search(r"superior|gradua|mestr|doutor|especializ|p[óo]s", cel[1], re.I) and cel[0]:
                    cur.append(f"{cel[0]} ({cel[1].lower()}), {caixa(cel[2])}" if cel[2] else f"{cel[0]} ({cel[1].lower()})")
            if cur:
                out["cur"] = cur[:3]
        if "Profissões" in ls:
            a = ls.index("Profissões") + 1
            pr = []
            while a < len(ls) and ls[a] not in ("Mandatos", "Produção Bibliográfica"):
                if ls[a].lower() not in ("político", "política"):
                    pr.append(ls[a])
                a += 1
            if pr:
                out["prof"] = pr
        if "Mandatos" in ls:
            a = ls.index("Mandatos") + 4
            md = []
            while a + 2 < len(ls) and re.match(r"\d{4}$", ls[a + 1] or "") and re.match(r"\d{4}$", ls[a + 2] or ""):
                md.append([ls[a], ls[a + 1], ls[a + 2]])
                a += 3
            if md:
                out["mds"] = md
    return out


def _tel(t):
    d = re.sub(r"\D", "", str(t or ""))
    if len(d) == 8:
        return f"(61) {d[:4]}-{d[4:]}"
    if len(d) == 10:
        return f"({d[:2]}) {d[2:6]}-{d[6:]}"
    return str(t or "").strip()


def _cargo(c, sexo):
    """'Governador - MG' -> 'governador de MG' / 'governadora de MG'."""
    m = re.match(r"(.+?)\s*-\s*([A-Z]{2})$", c.strip())
    nome, uf = (m.group(1), m.group(2)) if m else (c.strip(), "")
    nome = nome.lower()
    if sexo == "F":
        nome = re.sub(r"(senador|governador|vereador|prefeito|deputado)", lambda x: {"senador": "senadora", "governador": "governadora", "vereador": "vereadora",
                                                                                     "prefeito": "prefeita", "deputado": "deputada"}[x.group(1)], nome)
    return nome + (f" ({uf})" if uf else "")


def minibio(p):
    partes = []
    nome = p.get("nc") or ""
    if p.get("dn") or p.get("nat"):
        s = (nome + " nasceu") if nome else "Nasceu"
        if p.get("nat"):
            s += f" em {p['nat']}"
        if p.get("dn"):
            s += f", em {p['dn']}" if p.get("nat") else f" em {p['dn']}"
        partes.append(s + ".")
    if p.get("prof"):
        pr = p["prof"]
        pr = [x.replace("(a)", "a" if p.get("sx") == "F" else "") for x in pr]
        s = ", ".join(pr[:-1]) + (" e " if len(pr) > 1 else "") + pr[-1]
        partes.append(s[:1].upper() + s[1:] + ".")
    if p.get("cur"):
        partes.append("Formação: " + "; ".join(p["cur"]) + ".")
    if p.get("mds"):
        md = [f"{_cargo(c, p.get('sx'))}, {a}-{b}" if a != b else f"{_cargo(c, p.get('sx'))}, {a}" for c, a, b in p["mds"]]
        partes.append("Mandatos registrados pelo Senado: " + "; ".join(md) + ".")
    return " ".join(partes)


def um(i):
    d = _get(f"{LEGIS}/senador/{i}.json", js=True)
    if not d:
        return i, None, None
    par = d["DetalheParlamentar"]["Parlamentar"]
    idp = par.get("IdentificacaoParlamentar") or {}
    db = par.get("DadosBasicosParlamentar") or {}
    p = {"sx": "F" if str(idp.get("SexoParlamentar", "")).startswith("F") else "M"}
    if idp.get("NomeCompletoParlamentar"):
        p["nc"] = nome_proprio(idp["NomeCompletoParlamentar"])
    if db.get("DataNascimento"):
        p["dn"] = "/".join(db["DataNascimento"][:10].split("-")[::-1])
    if db.get("Naturalidade"):
        p["nat"] = db["Naturalidade"] + (f" ({db['UfNaturalidade']})" if db.get("UfNaturalidade") else "")
    tels = [_tel(t.get("NumeroTelefone")) for t in _lista((par.get("Telefones") or {}).get("Telefone")) if t.get("IndicadorFax") != "Sim"]
    if tels:
        p["tel"] = " / ".join(dict.fromkeys(tels))
    if idp.get("EmailParlamentar"):
        p["em"] = idp["EmailParlamentar"].strip().lower()
    if db.get("EnderecoParlamentar"):
        p["gab"] = re.sub(r"\s+", " ", db["EnderecoParlamentar"]).strip()
    h = _get(PERFIL + str(i))
    if h:
        p.update(ler_perfil(h))
    p["bio"] = minibio(p)
    foto = None
    try:
        r = S.get(f"https://legis.senado.leg.br/senadores/fotos-oficiais/{i}", timeout=60)
        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
            foto = reduzir(r.content)
    except Exception:
        pass
    return i, p, foto


def reduzir(b, larg=240):
    from PIL import Image
    im = Image.open(io.BytesIO(b)).convert("RGB")
    if im.width > larg:
        im = im.resize((larg, round(im.height * larg / im.width)), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=80, optimize=True, progressive=True)
    return out.getvalue()


def gerar(saida, ids, site_url, log=print):
    os.makedirs(os.path.join(saida, "f"), exist_ok=True)
    ant = {}
    try:
        r = S.get(site_url + "perfis.json", timeout=60)
        if r.status_code == 200:
            ant = r.json()
    except Exception:
        pass
    P, nf, reap = {}, 0, 0
    with cf.ThreadPoolExecutor(4) as ex:
        for i, p, foto in ex.map(um, ids):
            if p is None and str(i) in ant:
                p = ant[str(i)]; reap += 1
            if p is not None:
                P[str(i)] = p
            if foto is None:
                try:
                    r = S.get(site_url + f"f/{i}.jpg", timeout=60)
                    if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
                        foto = r.content
                except Exception:
                    pass
            if foto:
                open(os.path.join(saida, "f", f"{i}.jpg"), "wb").write(foto); nf += 1
                if str(i) in P:
                    P[str(i)]["f"] = 1
    json.dump(P, open(os.path.join(saida, "perfis.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    log(f"  perfis: {len(P)} de {len(ids)} ({reap} reaproveitados da versão publicada), {nf} fotos")
    return P, nf


if __name__ == "__main__":  # teste: python robo/perfis.py SAIDA id1 id2 ...
    import sys
    gerar(sys.argv[1], [int(x) for x in sys.argv[2:]], "https://mateuszani.github.io/rankingdadireitaplacardosenado/")
    print(json.dumps(json.load(open(os.path.join(sys.argv[1], "perfis.json"))), ensure_ascii=False, indent=1))
