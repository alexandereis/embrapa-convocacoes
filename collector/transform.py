"""Recalcula TODAS as metricas do dashboard a partir dos dados brutos.

Independente da fonte: recebe um RawData e devolve o data.json final.
Aqui mora a inteligencia do coletor -- nada vem "pronto" da fonte, exceto
os poucos campos que exigem historico diario fino (complementados via extras).
"""
import re
import unicodedata
from collections import defaultdict, OrderedDict
from datetime import date, datetime, timedelta, timezone
import geo
import timeline

_BR = timezone(timedelta(hours=-3))   # Brasilia (UTC-3) — "hoje" igual ao diario



def _iso_week(dstr):
    y, w, _ = datetime.strptime(dstr, "%Y-%m-%d").isocalendar()
    return f"{y}-W{w:02d}"


def _month(dstr):
    return dstr[:7]


def _business_days(d0, d1):
    n, cur = 0, d0
    while cur < d1:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            n += 1
    return n


# O catalogo do edital escreve "Técnico" com acento; a ordem era procurada por
# "Tecnico" e nao achava, entao o cargo caia para o fim da lista (depois de
# Assistente) tanto nos cards quanto no quadro de desistencias.
_ORDEM_CARGO = {"pesquisador": 0, "analista": 1, "tecnico": 2, "assistente": 3}


def _ordem_cargo(cargo):
    c = unicodedata.normalize("NFKD", str(cargo or "")).encode("ascii", "ignore")
    return _ORDEM_CARGO.get(c.decode().strip().lower(), 9)


def _cota(colocacao):
    """Extrai a cota da colocacao (ex.: '10ª AC', 'REC 2º PCD')."""
    s = (colocacao or "").upper()
    if "PPP" in s:
        return "PPP"
    if "PCD" in s or "PNE" in s:
        return "PCD"
    # "PP" solto e "PPP" com um caractere perdido na digitacao da fonte -- nao
    # existe cota "PP" no edital. Sem isso a pessoa ficava sozinha num balde
    # "Outros" no grafico de cotas. O \b evita casar com o proprio "PPP".
    if re.search(r"\bPP\b", s):
        return "PPP"
    if "AC" in s:
        return "AC"
    return "Outros"


def _scale_series(series, target):
    """Escala os valores de uma serie {label,value} para que a soma seja
    exatamente `target`, preservando o formato (proporcao entre os periodos).

    Usado para reconciliar a curva historica (que vem de uma fonte datada
    INCOMPLETA) com os totais OFICIAIS exatos: a distribuicao mensal/semanal e
    uma estimativa do ritmo; o total final bate com o numero real.
    """
    s = sum(x["value"] for x in series)
    if s <= 0 or not target:
        return series
    f = target / s
    out, acc, running = [], 0.0, 0
    for x in series:
        acc += x["value"] * f
        v = round(acc) - running
        running += v
        out.append({**x, "value": v})
    drift = target - sum(x["value"] for x in out)
    if out and drift:
        out[-1]["value"] += drift
    return out


def _preencher_semanas(series, ate=None):
    """Poe as semanas ISO sem convocacao na serie, com valor zero.

    A serie semanal so tinha as semanas COM convocacao: a semana vazia sumia,
    o eixo do tempo encolhia e o ritmo parecia mais constante do que foi.
    `ate` (data de hoje) estende a serie ate a semana corrente, para uma fonte
    parada aparecer como semanas zeradas em vez de o grafico parar antes.
    """
    if not series:
        return []
    por_rotulo = {x["label"]: x["value"] for x in series}
    rotulos = sorted(por_rotulo)
    cur = datetime.strptime(rotulos[0] + "-1", "%G-W%V-%u").date()
    fim = datetime.strptime(rotulos[-1] + "-1", "%G-W%V-%u").date()
    if ate is not None:
        fim = max(fim, ate - timedelta(days=ate.isoweekday() - 1))
    out = []
    while cur <= fim:
        y, w, _ = cur.isocalendar()
        rot = f"{y}-W{w:02d}"
        out.append({"label": rot, "value": por_rotulo.get(rot, 0)})
        cur += timedelta(days=7)
    return out


def _vagas_opcao(o):
    """Situacao das vagas de UMA opcao.

    Ocupa vaga quem esta Contratado ou Aceitou (a contratar), ate o limite de
    vagas da opcao: o excedente de uma opcao (ha opcao com 4 contratados para 3
    vagas) nao preenche vaga de outra. Convocado que ainda nao respondeu pode
    desistir -- a vaga continua faltando, so que ja "em chamada".
    """
    vagas = o.get("vagas", 0) or 0
    seguros = o.get("contratados", 0) + o.get("em_contratacao", 0)
    ocupadas = min(vagas, seguros)
    faltam = vagas - ocupadas
    return {"ocupadas": ocupadas, "faltam": faltam,
            "em_chamada": min(faltam, o.get("aguardando", 0)),
            "excedente": max(0, seguros - vagas)}


def _resumo_vagas(opcoes):
    """Soma por cargo da situacao das vagas, respeitando o limite por opcao."""
    r = defaultdict(lambda: {"ocupadas": 0, "faltam": 0, "em_chamada": 0,
                             "opcoes_com_vaga": 0})
    for o in opcoes:
        v = _vagas_opcao(o)
        c = r[o.get("cargo", "")]
        c["ocupadas"] += v["ocupadas"]
        c["faltam"] += v["faltam"]
        c["em_chamada"] += v["em_chamada"]
        c["opcoes_com_vaga"] += 1 if v["faltam"] else 0
    return dict(r)


def _moving_avg(values, window):
    out = []
    for i in range(len(values)):
        seg = values[max(0, i - window + 1):i + 1]
        out.append(round(sum(seg) / len(seg), 1))
    return out


def build(raw):
    pessoas = raw.pessoas
    opcoes = raw.opcoes

    # ---------- status ----------
    por_status = defaultdict(int)
    for p in pessoas:
        por_status[p["status"]] += 1
    por_status = dict(por_status)

    # ---------- por cargo (a partir do resumo por opcao) ----------
    cg = defaultdict(lambda: {"total": 0, "em_contratacao": 0, "contratados": 0,
                              "convocados": 0, "desistencias": 0})
    for o in opcoes:
        c = cg[o["cargo"]]
        c["total"] += o["vagas"]
        c["em_contratacao"] += o["em_contratacao"] + o["aguardando"]
        c["contratados"] += o["contratados"]
        c["convocados"] += o["convocados"]
        c["desistencias"] += o["desistencias"]
    vagas_cargo = _resumo_vagas(opcoes)
    aceitaram = defaultdict(int)
    aguardando = defaultdict(int)
    for o in opcoes:
        aceitaram[o["cargo"]] += o["em_contratacao"]
        aguardando[o["cargo"]] += o["aguardando"]
    por_cargo = []
    for cargo, v in cg.items():
        total = v["total"] or 1
        vc = vagas_cargo.get(cargo, {})
        por_cargo.append({
            "cargo": cargo, "total": v["total"],
            # em_contratacao = aceitou + convocado sem resposta (todo mundo que
            # esta no meio do caminho). Mantido para quem ja le o arquivo.
            "em_contratacao": v["em_contratacao"],
            "aceitaram": aceitaram[cargo], "aguardando": aguardando[cargo],
            "contratados": v["contratados"],
            # % efetivamente contratado (fato consolidado)
            "pct_contratado": round(v["contratados"] / total * 100, 2),
            # Vaga ocupada = Contratado ou Aceitou, limitado as vagas de cada
            # opcao (ver _vagas_opcao). Antes somava o cargo inteiro sem esse
            # limite e contava o convocado sem resposta como vaga ocupada:
            # dava 67 vagas em aberto quando faltavam 71.
            "ocupadas": vc.get("ocupadas", 0),
            "pct_preenchido": round(vc.get("ocupadas", 0) / total * 100, 2),
            "vagas_abertas": vc.get("faltam", 0),
            "em_chamada": vc.get("em_chamada", 0),
            "opcoes_com_vaga": vc.get("opcoes_com_vaga", 0),
        })
    por_cargo.sort(key=lambda x: _ordem_cargo(x["cargo"]))

    # ---------- desistencias por cargo ----------
    desist = [{"cargo": "Todos",
               "desistencias": sum(c["desistencias"] for c in cg.values()),
               "convocacoes": sum(c["convocados"] for c in cg.values()), "pct": 0}]
    for cargo, v in cg.items():
        conv = v["convocados"] or 1
        desist.append({"cargo": cargo, "desistencias": v["desistencias"],
                       "convocacoes": v["convocados"],
                       "pct": round(v["desistencias"] / conv * 100, 2)})
    for d in desist:
        conv = d["convocacoes"] or 1
        d["pct"] = round(d["desistencias"] / conv * 100, 2)
    desist.sort(key=lambda x: (x["cargo"] != "Todos", _ordem_cargo(x["cargo"])))

    # ---------- distribuicao de opcoes por nº de candidatos/convocados ----------
    buckets = OrderedDict([("1-5", 0), ("6-10", 0), ("11-15", 0), ("16-20", 0), (">20", 0)])
    for o in opcoes:
        n = o["convocados"]
        key = "1-5" if n <= 5 else "6-10" if n <= 10 else "11-15" if n <= 15 else "16-20" if n <= 20 else ">20"
        buckets[key] += 1
    options_distribution = {"buckets": [{"range": k, "count": v} for k, v in buckets.items()]}

    # ---------- series temporais (recomputadas das datas) ----------
    conv_dates = sorted(c["date"] for c in raw.convocacoes if c.get("date"))
    weekly = defaultdict(int)
    for ds in conv_dates:
        weekly[_iso_week(ds)] += 1
    weekly_series = _preencher_semanas(
        [{"label": k, "value": weekly[k]} for k in sorted(weekly)],
        ate=datetime.now(_BR).date())

    contr_dates = sorted(c["date"] for c in raw.contratacoes if c.get("date"))
    monthly = defaultdict(int)
    for ds in contr_dates:
        monthly[_month(ds)] += 1
    monthly_contr = []
    for k in sorted(monthly):
        y, m = k.split("-")
        monthly_contr.append({"label": f"{m}/{y[2:]}", "value": monthly[k]})

    # velocidade diaria (ultimos 15 dias, ate HOJE) — a partir do DIARIO (datas
    # reais do backfill + coletas). A serie de eventos nao recebe o backfill,
    # entao usariamos dados furados; o diario tem o ritmo real dia a dia.
    ex = raw.extras or {}
    novos_por_dia = ex.get("novos_por_dia") or {}
    if novos_por_dia:
        hoje_d = datetime.now(_BR).date()
        # calcula sobre 25 dias (15 exibidos + folga para a media movel de 10)
        dias = [(hoje_d - timedelta(days=i)).isoformat() for i in range(24, -1, -1)]
        vals = [novos_por_dia.get(d, 0) for d in dias]
        mm5 = _moving_avg(vals, 5)
        mm10 = _moving_avg(vals, 10)
        velocity = [{"date": dias[i], "convocados": vals[i], "mm5": mm5[i], "mm10": mm10[i]}
                    for i in range(len(dias))][-15:]
    elif conv_dates:
        # fallback (sem diario): comportamento antigo pela serie de eventos.
        daily = defaultdict(int)
        for ds in conv_dates:
            daily[ds] += 1
        d0 = datetime.strptime(conv_dates[0], "%Y-%m-%d").date()
        d1 = datetime.strptime(conv_dates[-1], "%Y-%m-%d").date()
        all_days, cur = [], d0
        while cur <= d1:
            all_days.append(cur.isoformat())
            cur += timedelta(days=1)
        vals = [daily.get(d, 0) for d in all_days]
        mm5 = _moving_avg(vals, 5)
        mm10 = _moving_avg(vals, 10)
        velocity = [{"date": all_days[i], "convocados": vals[i], "mm5": mm5[i], "mm10": mm10[i]}
                    for i in range(len(all_days))][-15:]
    else:
        velocity = []

    # ---------- unidades ----------
    pu = defaultdict(lambda: {"total": 0, "contratados": 0})
    for p in pessoas:
        u = p["unidade"] or "Nao informada"
        pu[u]["total"] += 1
        # por palavra-chave -> inclui "Contratado subjudice", igual ao KPI do
        # topo. Com igualdade exata o ranking ficava 1 a menos que o total.
        if timeline.balde_status(p["status"]) == "contratados":
            pu[u]["contratados"] += 1
    por_unidade = sorted(({"unidade": k, **v} for k, v in pu.items()),
                         key=lambda x: -x["total"])

    # ---------- aceites pendentes ----------
    aceites = [{"nome": p["nome"], "opcao": p["opcao"], "unidade": p["unidade"],
                "lotacao": p["lotacao"]}
               for p in pessoas if p["status"] in ("Aceitou", "Convocado")]

    # ---------- distribuicao por cota ----------
    pc = defaultdict(lambda: {"total": 0, "contratados": 0})
    for p in pessoas:
        c = _cota(p["colocacao"])
        pc[c]["total"] += 1
        if timeline.balde_status(p["status"]) == "contratados":
            pc[c]["contratados"] += 1
    ordem_cota = {"AC": 0, "PPP": 1, "PCD": 2, "Outros": 3}
    por_cota = sorted(({"cota": k, **v} for k, v in pc.items()),
                      key=lambda x: ordem_cota.get(x["cota"], 9))

    # ---------- general ----------
    total_vagas = sum(c["total"] for c in por_cargo)
    total_convocados = sum(c["convocados"] for c in cg.values()) or len(pessoas)
    total_contratados = sum(v for k, v in por_status.items()
                            if "contratado" in k.lower())
    # "Em processo" = aceitou + aguarda aceite (com as variantes subjudice).
    # Antes contava so o "Aceitou" exato, entao o KPI nao fechava com as vagas
    # em aberto: 833 contratados + 50 + 254 desistencias dava 1.137 de 1.144.
    total_em_processo = sum(n for st, n in por_status.items()
                            if timeline.balde_status(st) in ("em_contratacao",
                                                             "aguardando"))
    total_desist = sum(c["desistencias"] for c in cg.values())
    # As tres pontas tem que somar o total: se a fonte criar um status novo que
    # nao cai em balde nenhum, isso aparece aqui em vez de sumir calado.
    _soma = total_contratados + total_em_processo + total_desist
    if _soma != total_convocados:
        print(f"[coletor] ATENCAO: contratados({total_contratados}) + em processo"
              f"({total_em_processo}) + desistencias({total_desist}) = {_soma}, "
              f"mas ha {total_convocados} convocados. Falta status em algum balde.")

    # Reconcilia as series temporais com os totais OFICIAIS: a fonte datada
    # (seed) e incompleta, entao escalamos a distribuicao para somar o total
    # real. O formato (ritmo por periodo) e estimativa; o total final e exato.
    weekly_series = _scale_series(weekly_series, total_convocados)
    monthly_contr = _scale_series(monthly_contr, total_contratados)
    _alldates = conv_dates + contr_dates
    biz = (_business_days(datetime.strptime(min(_alldates), "%Y-%m-%d").date(),
                          datetime.now(_BR).date()) if _alldates else 0)
    media_mm10 = velocity[-1]["mm10"] if velocity else 0
    hoje = datetime.now(_BR).date().isoformat()

    # Quantas convocacoes CADA pessoa tem. Ha quem tenha sido chamado mais de
    # uma vez: em opcoes diferentes (outro cargo/area) ou na MESMA opcao por
    # duas listas de classificacao (cota e ampla concorrencia), em datas
    # diferentes. Cada chamada tem situacao propria -- da para estar Desistente
    # numa e Contratado noutra. Sao convocacoes reais, nao duplicata: o site
    # marca a linha para o leitor nao achar que e erro.
    convs_por_pessoa = defaultdict(int)
    for p in pessoas:
        convs_por_pessoa[timeline.norm_nome(p["nome"])] += 1

    changed_at = ex.get("changed_at") or {}
    # "Convocados hoje": novas convocacoes (novo=True) datadas de hoje, pelo
    # MESMO diario que alimenta a velocidade -> KPI e grafico batem.
    convocados_hoje = novos_por_dia.get(hoje, 0)
    if not novos_por_dia:
        convocados_hoje = sum(1 for c in (ex.get("changes") or [])
                              if c.get("date") == hoje and c.get("novo"))
    # Media/dia (10d) = media movel de 10 dias do proprio grafico de velocidade
    # (que ja vem do diario). Assim o numero do KPI bate exatamente com o grafico.
    media_diaria = round(media_mm10, 1)
    general = {
        "last_update": raw.last_update or datetime.now().strftime("%d/%m/%Y - %H:%M:%S"),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "generated_ts": int(datetime.now().timestamp()),
        "business_days_elapsed": biz,
        "total_convocados": total_convocados,
        "total_em_processo": total_em_processo,
        "total_contratados": total_contratados,
        "pct_desistencias": round(total_desist / (total_convocados or 1) * 100, 1),
        "convocados_hoje": convocados_hoje,
        "media_diaria_mm10": media_diaria,
        "avg_days_convocado_to_aceitou": ex.get("avg_days_convocado_to_aceitou", None),
        "vagas_edital": total_vagas,
        "vagas_ocupadas": sum(c["ocupadas"] for c in por_cargo),
        "vagas_abertas": sum(c["vagas_abertas"] for c in por_cargo),
        "vagas_em_chamada": sum(c["em_chamada"] for c in por_cargo),
        "opcoes_com_vaga": sum(c["opcoes_com_vaga"] for c in por_cargo),
        "fonte_ultima_mudanca": ex.get("fonte_ultima_mudanca"),
    }

    return {
        "general": general,
        "por_cargo": por_cargo,
        "desistencias": desist,
        "por_status": por_status,
        "por_unidade": por_unidade,
        "options_distribution": options_distribution,
        "cumulative": {
            "weekly": {"convocado": weekly_series},
            "monthly_contratados": {"contratados": monthly_contr},
        },
        "velocity": velocity,
        "opcoes": [{**o, **_vagas_opcao(o)} for o in opcoes],
        "por_cota": por_cota,
        "por_estado": geo.por_estado(pessoas)[0],
        "mudancas": ex.get("changes", []),
        "pessoas": [{"col": p["colocacao"], "nome": p["nome"], "opcao": p["opcao"],
                     "cargo": p.get("cargo", ""), "cota": _cota(p["colocacao"]),
                     "status": p["status"], "unidade": p["unidade"] or "Nao informada",
                     "lotacao": p["lotacao"],
                     "convs": convs_por_pessoa[timeline.norm_nome(p["nome"])],
                     "alterado_em": changed_at.get(
                         timeline.norm_key(p["opcao"], p["colocacao"], p["nome"]), "")}
                    for p in pessoas],
        "aceites_pendentes": aceites,
        "remaining_days": [{"cargo": "ALL",
                            "vagas_restantes": sum(c["vagas_abertas"] for c in por_cargo)}],
    }
