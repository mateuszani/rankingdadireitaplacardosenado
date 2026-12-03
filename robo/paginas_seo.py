"""Páginas estáticas de cada parlamentar (para o Google encontrar) + lista + sitemap.
Geradas pelo robô a cada atualização, ao lado do index.html."""
import os, re, json, html, unicodedata

UFN = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal",
       "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
       "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
       "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins"}
SITE = "https://nasruas.com.br"
E = lambda t: html.escape(str(t), quote=True)


def slug(t):
    t = unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def brl(v):
    if v is None:
        return "—"
    v = float(v)
    if v >= 1e9:
        return f"R$ {v/1e9:.2f} bi".replace(".", ",")
    if v >= 1e6:
        return f"R$ {v/1e6:.2f} mi".replace(".", ",")
    if v >= 1e3:
        return f"R$ {v/1e3:.1f} mil".replace(".", ",")
    return f"R$ {v:.0f}"


def n1(v):
    return "—" if v is None else f"{float(v):.1f}".replace(".", ",")


CSS = """*{box-sizing:border-box}body{margin:0;background:#071C12;color:#fff;font:16px/1.6 Poppins,system-ui,Arial,sans-serif}
a{color:#FFDD00}.f{height:6px;background:linear-gradient(90deg,#009639 0 70%,#FFDD00 70%)}
header{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:14px max(4vw,16px)}header img{height:46px}
header nav{margin-left:auto;display:flex;gap:6px;flex-wrap:wrap}header nav a{color:#fff;text-decoration:none;font-weight:700;font-size:14px;padding:8px 12px;border-radius:999px;background:rgba(255,255,255,.08)}
main{max-width:980px;margin:0 auto;padding:10px max(4vw,16px) 60px}h1{font:900 clamp(30px,5vw,54px)/1.05 Montserrat,"Arial Black",sans-serif;text-transform:uppercase;margin:10px 0 6px}
h2{font:900 22px Montserrat,"Arial Black",sans-serif;text-transform:uppercase;margin:30px 0 10px}.sub{opacity:.85;margin:0 0 18px}
.g{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px}.c{background:rgba(255,255,255,.06);border-radius:16px;padding:14px}
.c b{display:block;font:900 32px/1.1 Montserrat,"Arial Black",sans-serif;color:#FFDD00}.c span{font-size:14px;opacity:.85}
.cta{display:inline-block;margin:18px 10px 0 0;background:#FFDD00;color:#071C12;font-weight:800;text-decoration:none;border-radius:999px;padding:12px 20px}
.cta.o{background:transparent;color:#FFDD00;border:2px solid #FFDD00}.v{padding:10px 12px;border-radius:12px;margin:8px 0;background:rgba(255,255,255,.05);border-left:5px solid #888}
.v.ok{border-color:#009639}.v.no{border-color:#d93636}.sm{font-size:13px;opacity:.75}table{width:100%;border-collapse:collapse}td,th{padding:8px 6px;border-bottom:1px solid rgba(255,255,255,.1);text-align:left}
footer{max-width:980px;margin:0 auto;padding:20px max(4vw,16px) 40px;font-size:13px;opacity:.75}"""


def _page(title, desc, canon, body, ld, base_radar, nome_casa):
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{canon}">
<meta name="robots" content="index,follow"><meta name="theme-color" content="#071C12"><link rel="icon" href="{SITE}/img/logo-cor.png">
<meta property="og:type" content="profile"><meta property="og:site_name" content="Movimento Nas Ruas"><meta property="og:locale" content="pt_BR">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{canon}">
<meta property="og:image" content="{SITE}/img/og-nasruas.jpg"><meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@900&family=Poppins:wght@400;700;800&display=swap" rel="stylesheet">
<style>{CSS}</style>
{"".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False) + '</script>' for x in ld)}
</head><body><div class="f"></div>
<header><a href="{SITE}/"><img src="{SITE}/img/logo-branca.png" alt="Movimento Nas Ruas"></a><nav><a href="{SITE}/radar/">Radar do Congresso</a><a href="{base_radar}">{nome_casa}</a><a href="{SITE}/participe/">Participe</a></nav></header>
<main>{body}</main>
<footer>Radar Nas Ruas, do Movimento Nas Ruas. Dados oficiais públicos; a Nota Nas Ruas segue uma regra pública e igual para todos, que inclui o alinhamento com as posições do movimento em votações escolhidas pela coordenação. <a href="{base_radar}#nota">Como a nota é calculada</a>.</footer>
</body></html>"""


def gerar(saida, casa, DEPS, NOTA, CU, EMD, NR, data, det=None):
    """casa: 'camara' ou 'senado'. DEPS [id,nome,partido,uf,...]; NOTA [id,nota,sp,sv,sl,sc,rp,rv,rl,rc];
    CU linhas com [id, custo_total, ...]; EMD linhas com [id, ..., pago em [3]]; NR (pode ser None); det {id:{votacao:voto}}."""
    cam = casa == "camara"
    pasta = "deputado" if cam else "senador"
    cargo = "Deputado federal" if cam else "Senador"
    cargo_pl = "deputados federais" if cam else "senadores"
    nome_casa = "Câmara dos Deputados" if cam else "Senado Federal"
    da_casa = "da Câmara dos Deputados" if cam else "do Senado Federal"
    na_casa = "na Câmara dos Deputados" if cam else "no Senado Federal"
    base = f"{SITE}/radarnasruascamarafederal/" if cam else f"{SITE}/radarnasruassenado/"
    ntm = {r[0]: r for r in NOTA}
    cum = {r[0]: r for r in CU}
    emm = {r[0]: r for r in EMD}
    rank = sorted([r for r in NOTA if r[1] is not None], key=lambda r: -r[1])
    pos = {r[0]: i + 1 for i, r in enumerate(rank)}
    usados, links = set(), []
    nrv = (NR or {}).get("v") or []
    ali = (NR or {}).get("a") or {}
    eq = (NR or {}).get("e") or {}
    for d in DEPS:
        i, nome, part, uf = d[0], d[1], d[2], d[3]
        sl = slug(nome) or str(i)
        if sl in usados:
            sl = f"{sl}-{i}"
        usados.add(sl)
        url = f"{base}{pasta}/{sl}/"
        nt = ntm.get(i)
        nota = nt[1] if nt else None
        a = ali.get(i) or ali.get(str(i))
        e = eq.get(i) or eq.get(str(i))
        custo = cum.get(i, [i, None])[1]
        pago = emm.get(i, [i, 0, 0, 0])[3] if i in emm else None
        ufn = UFN.get(uf, uf)
        title = f"{nome} ({part}-{uf}): nota, votos, presença e gastos | Radar Nas Ruas"
        desc = (f"{cargo} {nome} ({part}-{uf}): Nota Nas Ruas {n1(nota)} de 10"
                + (f", {pos[i]}º de {len(rank)}" if i in pos else "")
                + f". Veja como vota, presença no plenário, custo do mandato e emendas, com dados oficiais {da_casa}.")
        cards = [f'<div class="c"><b>{n1(nota)}</b><span>Nota Nas Ruas de 0 a 10' + (f" · {pos[i]}º de {len(rank)}" if i in pos else "") + "</span></div>"]
        if a and a[0] is not None:
            cards.append(f'<div class="c"><b>{n1(a[0])}%</b><span>alinhamento com o Nas Ruas em {a[1]} votações acompanhadas</span></div>')
        if nt and nt[6] is not None:
            cards.append(f'<div class="c"><b>{n1(nt[6])}%</b><span>presença {"no plenário" if cam else "nas votações"}</span></div>')
        if custo:
            cards.append(f'<div class="c"><b>{brl(custo)}</b><span>custo do mandato desde 2023 (registrado)</span></div>')
        if pago is not None:
            cards.append(f'<div class="c"><b>{brl(pago)}</b><span>em emendas já pagas</span></div>')
        if e and e[0] is not None:
            cards.append(f'<div class="c"><b>{n1(e[0])}</b><span>qualidade das emendas: {n1(e[1])}% para saúde, segurança, educação e infraestrutura</span></div>')
        votos = ""
        dd = (det or {}).get(i) or (det or {}).get(str(i)) or {}
        if nrv and dd:
            lab = {"S": "Sim", "N": "Não", "A": "Abstenção", "O": "Obstrução", "-": "Não votou"}
            itens = []
            for v in nrv:
                if v[0] not in dd:
                    continue
                meu = dd[v[0]]
                ok = meu == v[4]
                itens.append(f'<div class="v {"ok" if ok else "no"}"><div class="sm">{"/".join(v[1].split("-")[::-1])}{" · " + E(v[2]) if v[2] else ""}</div>'
                             f'<div>{E(v[3] or "Votação nominal")}</div><div class="sm">Votou: <b>{lab.get(meu, E(meu))}</b> · Nas Ruas orientou: <b>{"Sim" if v[4] == "S" else "Não"}</b> · {"alinhado" if ok else "não alinhado"}</div></div>')
            if itens:
                votos = f"<h2>Como votou nas pautas do Nas Ruas</h2>{''.join(itens)}"
        body = (f'<p class="sm"><a href="{SITE}/radar/">Radar</a> › <a href="{base}{pasta}/">{cargo_pl.capitalize()}</a> › <a href="{SITE}/radar/#uf-{uf}">{E(ufn)}</a></p>'
                f"<h1>{E(nome)}</h1><p class=\"sub\">{cargo} · {E(part)} · {E(ufn)}</p>"
                f'<div class="g">{"".join(cards)}</div>'
                f"<p style=\"margin-top:18px\">Esta página resume como {E(nome)} ({E(part)}-{uf}) trabalha {na_casa}: presença, votos, propostas, gastos e emendas, "
                f"com dados oficiais atualizados em {E(data)}. A ficha completa mostra as últimas votações, o gasto mês a mês, as propostas apresentadas e cada emenda.</p>"
                f'<a class="cta" href="{base}#d-{i}">Ver a ficha completa</a><a class="cta o" href="{base}#comparar">Comparar com outro {"deputado" if cam else "senador"}</a>'
                f'<a class="cta o" href="{SITE}/radar/#uf-{uf}">Bancada de {E(ufn)}</a>{votos}')
        ld = [{"@context": "https://schema.org", "@type": "Person", "name": nome, "jobTitle": cargo,
               "affiliation": {"@type": "Organization", "name": part}, "workLocation": {"@type": "Place", "name": f"{nome_casa}, Brasília"},
               "homeLocation": {"@type": "AdministrativeArea", "name": ufn}, "url": url},
              {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": "Radar Nas Ruas", "item": f"{SITE}/radar/"},
                  {"@type": "ListItem", "position": 2, "name": cargo_pl.capitalize(), "item": f"{base}{pasta}/"},
                  {"@type": "ListItem", "position": 3, "name": nome, "item": url}]}]
        dirp = os.path.join(saida, pasta, sl)
        os.makedirs(dirp, exist_ok=True)
        open(os.path.join(dirp, "index.html"), "w", encoding="utf-8").write(_page(title, desc, url, body, ld, base, nome_casa))
        links.append((nome, part, uf, nota, i, f"{base}{pasta}/{sl}/"))
    # lista com todos (página que o Google usa para achar os perfis)
    por_uf = {}
    for l in links:
        por_uf.setdefault(l[2], []).append(l)
    corpo = [f"<h1>Todos os {cargo_pl}</h1><p class=\"sub\">Nota Nas Ruas, partido e estado de cada um dos {len(links)} {cargo_pl}, com dados oficiais atualizados em {E(data)}.</p>"]
    for uf in sorted(por_uf, key=lambda u: UFN.get(u, u)):
        rows = "".join(f'<tr><td><a href="{l[5]}">{E(l[0])}</a></td><td>{E(l[1])}</td><td>{n1(l[3])}</td></tr>'
                       for l in sorted(por_uf[uf], key=lambda l: (l[3] is None, -(l[3] or 0))))
        corpo.append(f'<h2>{E(UFN.get(uf, uf))}</h2><table><thead><tr><th>Nome</th><th>Partido</th><th>Nota</th></tr></thead><tbody>{rows}</tbody></table>')
    lt = f"Todos os {cargo_pl}: nota, partido e estado | Radar Nas Ruas"
    ld_list = [{"@context": "https://schema.org", "@type": "CollectionPage", "name": lt, "url": f"{base}{pasta}/"}]
    os.makedirs(os.path.join(saida, pasta), exist_ok=True)
    open(os.path.join(saida, pasta, "index.html"), "w", encoding="utf-8").write(
        _page(lt, f"Lista de todos os {cargo_pl} com a Nota Nas Ruas, o partido e o estado. Dados oficiais {da_casa}.", f"{base}{pasta}/",
              "".join(corpo), ld_list, base, nome_casa))
    hoje = str(data)
    try:
        dia, mes, ano = hoje.split("/")
        hoje = f"{ano}-{mes}-{dia}"
    except ValueError:
        hoje = ""
    lm = f"<lastmod>{hoje}</lastmod>" if hoje else ""
    us = [base, f"{base}{pasta}/"] + [l[5] for l in links]
    open(os.path.join(saida, "sitemap.xml"), "w", encoding="utf-8").write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(f"<url><loc>{u}</loc>{lm}</url>" for u in us) + "\n</urlset>\n")
    return len(links)
