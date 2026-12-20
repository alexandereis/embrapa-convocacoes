#!/usr/bin/env python3
"""Testes do transform.py -- roda com `python collector/test_transform.py`."""
import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import transform  # noqa: E402


class TestCota(unittest.TestCase):
    """A cota sai da COLOCACAO, que vem como texto livre da fonte."""

    def test_ampla_concorrencia(self):
        self.assertEqual(transform._cota("10ª AC"), "AC")

    def test_ppp(self):
        self.assertEqual(transform._cota("2º PPP"), "PPP")

    def test_pcd(self):
        self.assertEqual(transform._cota("1º PCD"), "PCD")

    def test_pne_conta_como_pcd(self):
        self.assertEqual(transform._cota("3º PNE"), "PCD")

    def test_reconvocacao_mantem_a_cota(self):
        self.assertEqual(transform._cota("REC 2º PCD"), "PCD")

    def test_pp_truncado_e_ppp(self):
        """A fonte tem uma linha com "1º PP" -- PPP com um caractere perdido.
        Sem isso ela ficava sozinha num balde "Outros" no grafico de cotas."""
        self.assertEqual(transform._cota("1º PP"), "PPP")

    def test_ppp_nao_e_confundido_com_pp(self):
        self.assertEqual(transform._cota("45º PPP"), "PPP")

    def test_colocacao_desconhecida_nao_e_chutada(self):
        self.assertEqual(transform._cota("1º XYZ"), "Outros")

    def test_colocacao_vazia(self):
        self.assertEqual(transform._cota(""), "Outros")


class TestOrdemDosCargos(unittest.TestCase):
    """O catalogo do edital escreve "Técnico" com acento; a ordem procurava
    sem acento e o cargo caia para o fim, depois de Assistente."""

    def test_ordem_canonica(self):
        cargos = ["Assistente", "Técnico", "Analista", "Pesquisador"]
        self.assertEqual(sorted(cargos, key=transform._ordem_cargo),
                         ["Pesquisador", "Analista", "Técnico", "Assistente"])

    def test_cargo_desconhecido_vai_para_o_fim(self):
        self.assertGreater(transform._ordem_cargo("Cargo Novo"),
                           transform._ordem_cargo("Assistente"))


def _op(cargo, vagas, contratados=0, aceitou=0, aguardando=0, opcao="1"):
    """Opcao no formato do resumo do extractor (em_contratacao = aceitou)."""
    return {"opcao": opcao, "cargo": cargo, "vagas": vagas,
            "contratados": contratados, "em_contratacao": aceitou,
            "aguardando": aguardando, "convocados": contratados + aceitou + aguardando,
            "desistencias": 0}


class TestVagasDaOpcao(unittest.TestCase):
    """Vaga ocupada = Contratado ou Aceitou, LIMITADO as vagas da propria
    opcao. Quem foi so convocado ainda pode desistir: a vaga segue em aberto,
    so que ja "em chamada"."""

    def test_opcao_com_vaga_sobrando(self):
        v = transform._vagas_opcao(_op("Analista", 6, contratados=3, aceitou=1, aguardando=1))
        self.assertEqual((v["ocupadas"], v["faltam"], v["em_chamada"], v["excedente"]),
                         (4, 2, 1, 0))

    def test_opcao_lotada_alem_das_vagas_nao_passa_de_100(self):
        """A 40001074 tem 4 contratados para 3 vagas. O excedente nao pode
        'preencher' vaga de outra opcao no total do cargo."""
        v = transform._vagas_opcao(_op("Pesquisador", 3, contratados=4))
        self.assertEqual((v["ocupadas"], v["faltam"], v["excedente"]), (3, 0, 1))

    def test_em_chamada_nao_passa_do_que_falta(self):
        v = transform._vagas_opcao(_op("Tecnico", 2, contratados=2, aguardando=1))
        self.assertEqual((v["faltam"], v["em_chamada"]), (0, 0))

    def test_opcao_sem_vagas_no_catalogo(self):
        v = transform._vagas_opcao(_op("Analista", 0, contratados=1))
        self.assertEqual((v["ocupadas"], v["faltam"], v["excedente"]), (0, 0, 1))


class TestResumoDeVagas(unittest.TestCase):
    def test_excedente_de_uma_opcao_nao_cobre_vaga_de_outra(self):
        opcoes = [_op("Pesquisador", 3, contratados=4, opcao="a"),
                  _op("Pesquisador", 5, contratados=3, opcao="b")]
        r = transform._resumo_vagas(opcoes)["Pesquisador"]
        # sem o limite por opcao daria 7 de 8 (falta 1); o certo e falta 2.
        self.assertEqual((r["ocupadas"], r["faltam"], r["opcoes_com_vaga"]), (6, 2, 1))

    def test_convocado_sem_resposta_nao_ocupa_vaga(self):
        opcoes = [_op("Analista", 4, contratados=2, aceitou=1, aguardando=1)]
        r = transform._resumo_vagas(opcoes)["Analista"]
        self.assertEqual((r["ocupadas"], r["faltam"], r["em_chamada"]), (3, 1, 1))


class TestBuildUsaAContaPorOpcao(unittest.TestCase):
    """O data.json que o site le tem que trazer a mesma conta dos helpers."""

    def setUp(self):
        from extractors.base import RawData
        pessoa = lambda nome, op, st: {"nome": nome, "opcao": op, "status": st,
                                       "colocacao": "1º AC", "unidade": "CNPSO - Soja",
                                       "lotacao": "Londrina", "cargo": "Pesquisador"}
        self.raw = RawData(
            last_update="20/12/2026 02:16",
            pessoas=[pessoa("A", "a", "Contratado"), pessoa("B", "a", "Contratado"),
                     pessoa("C", "b", "Aceitou"), pessoa("D", "b", "Convocado")],
            opcoes=[_op("Pesquisador", 1, contratados=2, opcao="a"),
                    _op("Pesquisador", 3, aceitou=1, aguardando=1, opcao="b")],
            convocacoes=[{"date": "2026-10-05"}, {"date": "2026-10-26"}],
            contratacoes=[{"date": "2026-11-03"}])

    def test_cargo_e_geral(self):
        d = transform.build(self.raw)
        c = d["por_cargo"][0]
        self.assertEqual((c["ocupadas"], c["vagas_abertas"], c["em_chamada"],
                          c["opcoes_com_vaga"], c["pct_preenchido"]), (2, 2, 1, 1, 50.0))
        g = d["general"]
        self.assertEqual((g["vagas_ocupadas"], g["vagas_abertas"], g["vagas_em_chamada"]),
                         (2, 2, 1))
        self.assertEqual(d["remaining_days"][0]["vagas_restantes"], 2)

    def test_opcao_traz_o_que_falta(self):
        d = transform.build(self.raw)
        b = next(o for o in d["opcoes"] if o["opcao"] == "b")
        self.assertEqual((b["ocupadas"], b["faltam"], b["em_chamada"]), (1, 2, 1))

    def test_semana_vazia_entra_no_grafico(self):
        d = transform.build(self.raw)
        sem = d["cumulative"]["weekly"]["convocado"]
        # W41..W44 com W42 e W43 zeradas; depois, zeros ate a semana de hoje
        self.assertEqual([x["label"] for x in sem][:4],
                         ["2026-W41", "2026-W42", "2026-W43", "2026-W44"])
        self.assertEqual([x["value"] for x in sem][1:3], [0, 0])
        y, w, _ = datetime.now(transform._BR).date().isocalendar()
        self.assertEqual(sem[-1]["label"], f"{y}-W{w:02d}")


class TestSemanasSemConvocacao(unittest.TestCase):
    """Semana sem convocacao tem que aparecer como zero: pular a semana
    encolhe o eixo do tempo e o ritmo parece mais constante do que foi."""

    def test_preenche_semanas_vazias_com_zero(self):
        serie = [{"label": "2026-W41", "value": 7}, {"label": "2026-W44", "value": 18}]
        self.assertEqual(transform._preencher_semanas(serie),
                         [{"label": "2026-W41", "value": 7},
                          {"label": "2026-W42", "value": 0},
                          {"label": "2026-W43", "value": 0},
                          {"label": "2026-W44", "value": 18}])

    def test_atravessa_a_virada_do_ano(self):
        serie = [{"label": "2025-W52", "value": 1}, {"label": "2026-W02", "value": 2}]
        self.assertEqual([x["label"] for x in transform._preencher_semanas(serie)],
                         ["2025-W52", "2026-W01", "2026-W02"])

    def test_serie_vazia(self):
        self.assertEqual(transform._preencher_semanas([]), [])

    def test_vai_ate_a_semana_de_hoje(self):
        # fonte parada: as semanas sem chamada ate hoje tambem aparecem,
        # senao o grafico termina na ultima semana ativa e esconde a parada
        from datetime import date
        serie = [{"label": "2026-W49", "value": 5}]
        self.assertEqual(transform._preencher_semanas(serie, ate=date(2026, 12, 20)),
                         [{"label": "2026-W49", "value": 5},
                          {"label": "2026-W50", "value": 0},
                          {"label": "2026-W51", "value": 0}])

    def test_hoje_antes_do_fim_nao_corta_a_serie(self):
        from datetime import date
        serie = [{"label": "2026-W49", "value": 5}, {"label": "2026-W50", "value": 3}]
        self.assertEqual(len(transform._preencher_semanas(serie, ate=date(2026, 12, 1))), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
