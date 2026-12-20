# Painel de Convocações · Concurso EMBRAPA 2025

### 🔗 Acesse o painel: **https://alexandereis.github.io/embrapa-convocacoes/**

Um painel público e gratuito que acompanha, em tempo quase real, o andamento das
**convocações e contratações do Concurso Público da EMBRAPA 2025**. Reúne num só
lugar, de forma visual e fácil de entender, tudo o que um candidato precisa para
saber **como anda a fila da sua opção de vaga** — sem precisar abrir planilhas,
cruzar editais ou interpretar tabelas cruas.

## Para que serve

Durante a fase de nomeações, as informações ficam espalhadas e mudam o tempo todo:
quem foi convocado, quem aceitou, quem desistiu, quantas vagas de cada cargo já
foram preenchidas, qual o ritmo das chamadas. O painel transforma esse fluxo em
**indicadores claros e gráficos**, respondendo de relance perguntas como:

- Quantas pessoas já foram convocadas, aceitaram e foram efetivamente contratadas?
- Quantas vagas ainda estão em aberto, por cargo e por opção?
- Qual a taxa de desistência e como ela varia entre os cargos?
- Em que ritmo as convocações acontecem e qual a projeção de término?
- Como está a minha opção de vaga (situação e percentual preenchido)?

## O que você encontra no painel

- **Visão geral**: em uma frase, quantas das 1.027 vagas já estão ocupadas e
  quantas faltam; uma busca por **opção ou nome**; o **talhão** (um quadrado
  por vaga do edital, cargo a cargo: contratado, aceitou, convocado aguardando
  resposta ou sem ninguém); os números-chave com a variação do dia ("+N");
  **Onde ainda há vaga** (cada opção com vaga em aberto, por cargo); as
  **Mudanças recentes** dia a dia; a situação das convocações; a divisão por
  lista (ampla concorrência, PPP e PcD) e o quadro **Como contamos**.
- **Ficha da opção**: abre a partir de qualquer código, da busca ou de um
  quadrado do talhão. Mostra as vagas da opção, **até que colocação cada lista
  já foi chamada**, todos os convocados dela e um botão para **copiar o link
  direto** (`#opcao=CODIGO`).
- **Acompanhar opção**: a estrela fixa a opção no topo da visão geral (fica
  guardada no próprio navegador) e a notificação avisa quando ela muda.
- **Vagas por opção**: as ~189 opções com vagas, ocupadas, faltam, em chamada,
  convocações e desistências, com busca e filtros.
- **Convocados**: a lista completa, com cargo e subárea, filtros por cargo,
  situação, lista e unidade, e paginação.
- **Por cargo**: Pesquisador, Analista, Técnico e Assistente: ocupação,
  o que falta e a desistência de cada um.
- **Linha do tempo**: convocações por semana (semanas sem chamada aparecem como
  zero), contratações por mês, ritmo diário com médias móveis e o acumulado em
  % das vagas.
- **Unidades**: um **mapa do Brasil** por estado de lotação e o ranking das
  unidades.
- **Projeções**: estimativa de término pelo ritmo recente, já descontada a
  taxa de desistência.

Cada aba tem endereço próprio (`#opcoes`, `#convocados`, `#cargos`, `#ritmo`,
`#unidades`, `#projecoes`), então dá para compartilhar o link de uma aba.

A página **se atualiza sozinha**: quando há novidade na fonte, ela se renova sem
precisar apertar F5. O selo no topo diz quando o painel conferiu a fonte pela
última vez. E, com a sua permissão, o painel **avisa por notificação do
navegador** a cada nova convocação ou contratação, enquanto a aba estiver aberta.

## Como as vagas são contadas

- **Vaga ocupada** é quem está como *Contratado* ou *Aceitou* (é contratado no
  primeiro dia útil do mês seguinte), **até o número de vagas de cada opção**:
  uma opção com mais contratados que vagas não preenche vaga de outra opção.
- **Vaga em aberto** é a que não tem ninguém contratado nem com aceite. Se já há
  alguém convocado esperando para responder, ela aparece como *em chamada*,
  mas só conta como ocupada depois do aceite, porque a pessoa ainda pode
  desistir.
- **Desistência** soma as convocações que terminaram em *Desistente*,
  *Desclassificado* ou *Não se manifestou*.

## De onde vêm os dados

A fonte é o **painel oficial de convocações da EMBRAPA** (publicado pela própria
Empresa para acompanhamento público). A partir dele, este painel **recalcula todos
os indicadores do zero** — totais, percentuais, desistências, séries temporais,
rankings, distribuição por estado e projeções — em vez de repetir números prontos.
A coleta roda automaticamente ao longo do dia.

> Pessoas convocadas que ainda **não escolheram a localidade** aparecem como
> "aguardando escolha de localidade", exatamente como no painel oficial — e por
> isso não entram no mapa por estado até definirem a lotação.

Duas coisas o painel trata de propósito de forma diferente da tabela bruta:

- **Uma linha por convocação, não por pessoa.** Há quem tenha sido chamado mais
  de uma vez: em **opções diferentes** (outro cargo/área), na **mesma opção por
  duas listas de classificação** (primeiro pela cota, depois pela ampla
  concorrência, em datas diferentes) ou para a **mesma vaga em cidades
  diferentes**. Cada chamada tem situação própria, então a mesma pessoa pode
  aparecer desistente numa e contratada noutra. Não é repetição: o nome vem
  marcado com "N convocações" para deixar isso claro. O total de convocados
  **espelha a tabela oficial**, chamada por chamada.
- **Leitura desatualizada da fonte é descartada.** O painel oficial de vez em
  quando devolve uma versão antiga dos dados (cache), o que faria pessoas
  "voltarem" de contratadas para aceitas e depois avançarem de novo. Quando a
  coleta vem andando para trás, ela é ignorada e a anterior é mantida — a
  situação de cada pessoa só muda quando a fonte confirma.

## Aviso importante

Este é um painel **independente** de acompanhamento, **não é um canal oficial da
EMBRAPA**. Baseia-se em informações públicas e tem finalidade meramente
informativa. As projeções são estimativas estatísticas e **não representam
qualquer compromisso** do órgão quanto a prazos ou número de nomeações. Em caso de
dúvida, considere sempre os canais e publicações oficiais da EMBRAPA como
referência definitiva.

## Créditos

Desenvolvido por **Alexander Reis** · mapa do Brasil por simplemaps.com · a curva
histórica da linha do tempo foi semeada uma única vez a partir de dados públicos
mantidos pela comunidade de concurseiros.
