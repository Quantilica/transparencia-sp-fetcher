---
dataset:
  id: remuneracao
  fonte: transparencia-sp
  titulo: Remuneração dos servidores públicos do Estado de São Paulo
  resumo: Relação nominal e remuneração mensal dos servidores, aposentados e pensionistas do Estado de São Paulo, uma linha por pessoa e mês, com as parcelas da remuneração.
  orgao: Portal da Transparência do Estado de São Paulo (Controladoria Geral do Estado)
  pagina_oficial: https://www.transparencia.sp.gov.br/Remuneracao
  licenca: "O rodapé do portal mostra 'Todos os direitos reservados' e um link para a Licença Creative Commons 4.0 (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/deed.pt-br); a página de remuneração não detalha termos de uso (conferido em 2026-11-09)"
  periodicidade: mensal (a página não informa calendário de atualização)
  cobertura: {inicio: 2012-06, fim: em-curso}
  unidade: um servidor, aposentado ou pensionista em um mês
  granularidade: {espacial: órgão/entidade de lotação (texto livre), temporal: mês}
  formato_bruto: "três formas: RAR por mês (2012-06 a 2023-03; CSV Latin-1, ponto e vírgula, vírgula decimal, textos entre aspas), ZIP por mês (2023-04 em diante; CSV, ponto e vírgula, milhar com ponto e vírgula decimal) e CSV consolidado corrente (UTF-8 com BOM)"
  lake: {estado: convertido, particoes: [ano, mes], chave: [], colunas: 21}
  unidades_de_medida:
    valor_remuneracao_mes: R$
    valor_remuneracao_mes_com_abono_e_redutor: R$
    valor_ferias_13o_salario: R$
    valor_pagamentos_eventuais: R$
    valor_licenca_premio_indenizada: R$
    valor_abono_permanencia_outras_indenizacoes: R$
    valor_redutor_salarial: R$
    valor_total_bruto: R$
    valor_total_liquido: R$
  dados_pessoais:
    - {coluna: nome, categoria: "nome completo do servidor"}
    - {coluna: cpf, categoria: "CPF, parcialmente mascarado pela fonte (só no arquivo corrente e a partir de 2026-06)"}
    - {coluna: data_ingresso, categoria: "data de ingresso no serviço público, associada ao nome"}
    - {coluna: data_nomeacao_cargo, categoria: "data de nomeação, associada ao nome"}
    - {coluna: valor_remuneracao_mes, categoria: "remuneração nominal (e demais colunas de valores por servidor)"}
    - {coluna: valor_remuneracao_mes_com_abono_e_redutor, categoria: "remuneração nominal da série antiga (e demais colunas de valores por servidor)"}
  eras:
    - {desde: 2012-06, mudanca: "Série antiga (RAR): seis colunas, sem grupo; valores TOTDOMES, TOTBRUTO e TOTLIQ"}
    - {desde: 2012-10, mudanca: "Os mesmos três totais com o sufixo _FINAL (TOTMES_FINAL, TOTBRU_FINAL, TOTLIQ_FINAL), até 2016-05"}
    - {desde: 2016-06, mudanca: "Sete valores em cabeçalho abreviado (TOT_REMUN, TOT_FERIA13, TOT_PGEVEN, TOT_LIC_PRE, TOT_AB_PERM, TOT_REDUTOR, TOTLIQ_FINAL), sem total bruto; só 2016-06 e 2016-07"}
    - {desde: 2016-08, mudanca: "Cabeçalho por extenso (REMUNERAÇÃO DO MÊS, FÉRIAS E 13º SALÁRIO... TOTAL LÍQUIDO (R$)), dez colunas, sem grupo; de 2019-06 a 2021-02 19 meses (2019-06 e 2019-09 a 2021-02) trazem a coluna SITUAÇÃO, com os valores de GRUPO"}
    - {desde: 2021-06, mudanca: "Onze colunas, com GRUPO (ATIVOS, APOSENTADOS, PENSIONISTAS); o ZIP mensal a partir de 2023-04 mantém o mesmo cabeçalho, sem CPF"}
    - {desde: 2025-07, mudanca: "ZIP mensal com dezoito colunas e nomes de cabeçalho novos (REMUNERAÇÃO, FÉRIAS/13º, RENDIMENTO LÍQUIDO...), com situação funcional, regime, jornada, referência, grau e datas; o ZIP traz o mesmo arquivo em CSV e TXT"}
    - {desde: 2026-05, mudanca: "ZIP com o consolidado e um arquivo por grupo (ativos, aposentados e pensionistas); o CSV vem sem linha de cabeçalho e o TXT, com o cabeçalho antigo de onze colunas"}
    - {desde: 2026-06, mudanca: "Dezenove colunas, com CPF parcial e os cabeçalhos do arquivo corrente (SITUAÇÃO DE DESLIGAMENTO, JORNADA, INGRESSO, NOMEAÇÃO)"}
  revisado_em: 2026-12-14
  versao_fetcher: 0.4.0
---

# Remuneração dos servidores públicos do Estado de São Paulo

## Resumo

Relação nominal e remuneração mensal dos servidores e empregados públicos do Estado de São Paulo, incluindo aposentados e pensionistas, como o Portal da Transparência do Estado a publica. Para cada pessoa e mês traz o nome, o cargo, o órgão e as parcelas da remuneração (remuneração do mês, férias e 13º, pagamentos eventuais, licença prêmio indenizada, abono de permanência e outras indenizações, redutor salarial) e o total líquido. Os arquivos mais recentes trazem também situação funcional, regime de contratação e datas.

## Ficha técnica

<!-- gerado:ficha -->

| Campo | Valor |
|---|---|
| Dataset | `transparencia-sp/remuneracao` |
| Órgão | Portal da Transparência do Estado de São Paulo (Controladoria Geral do Estado) |
| Página oficial | https://www.transparencia.sp.gov.br/Remuneracao |
| Licença | O rodapé do portal mostra 'Todos os direitos reservados' e um link para a Licença Creative Commons 4.0 (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/deed.pt-br); a página de remuneração não detalha termos de uso (conferido em 2026-11-09) |
| Periodicidade | mensal (a página não informa calendário de atualização) |
| Cobertura | 2012-06 a em-curso |
| Unidade (uma linha) | um servidor, aposentado ou pensionista em um mês |
| Granularidade | espacial: órgão/entidade de lotação (texto livre); temporal: mês |
| Formato bruto | três formas: RAR por mês (2012-06 a 2023-03; CSV Latin-1, ponto e vírgula, vírgula decimal, textos entre aspas), ZIP por mês (2023-04 em diante; CSV, ponto e vírgula, milhar com ponto e vírgula decimal) e CSV consolidado corrente (UTF-8 com BOM) |
| Estado no lake | convertido |
| Partições | `ano`, `mes` |
| Chave | — |
| Colunas | 21 |
| Unidades de medida | `valor_remuneracao_mes`: R$; `valor_remuneracao_mes_com_abono_e_redutor`: R$; `valor_ferias_13o_salario`: R$; `valor_pagamentos_eventuais`: R$; `valor_licenca_premio_indenizada`: R$; `valor_abono_permanencia_outras_indenizacoes`: R$; `valor_redutor_salarial`: R$; `valor_total_bruto`: R$; `valor_total_liquido`: R$ |
| Dados pessoais | `nome_servidor` (nome completo do servidor); `cpf` (CPF, parcialmente mascarado pela fonte (só no arquivo corrente e a partir de 2026-06)); `data_ingresso` (data de ingresso no serviço público, associada ao nome); `data_nomeacao_cargo` (data de nomeação, associada ao nome); `valor_remuneracao_mes` (remuneração nominal (e demais colunas de valores por servidor)); `valor_remuneracao_mes_com_abono_e_redutor` (remuneração nominal da série antiga (e demais colunas de valores por servidor)) |
| Eras | 2012-06: Série antiga (RAR): seis colunas, sem grupo; valores TOTDOMES, TOTBRUTO e TOTLIQ; 2012-10: Os mesmos três totais com o sufixo _FINAL (TOTMES_FINAL, TOTBRU_FINAL, TOTLIQ_FINAL), até 2016-05; 2016-06: Sete valores em cabeçalho abreviado (TOT_REMUN, TOT_FERIA13, TOT_PGEVEN, TOT_LIC_PRE, TOT_AB_PERM, TOT_REDUTOR, TOTLIQ_FINAL), sem total bruto; só 2016-06 e 2016-07; 2016-08: Cabeçalho por extenso (REMUNERAÇÃO DO MÊS, FÉRIAS E 13º SALÁRIO... TOTAL LÍQUIDO (R$)), dez colunas, sem grupo; de 2019-06 a 2021-02 19 meses (2019-06 e 2019-09 a 2021-02) trazem a coluna SITUAÇÃO, com os valores de GRUPO; 2021-06: Onze colunas, com GRUPO (ATIVOS, APOSENTADOS, PENSIONISTAS); o ZIP mensal a partir de 2023-04 mantém o mesmo cabeçalho, sem CPF; 2025-07: ZIP mensal com dezoito colunas e nomes de cabeçalho novos (REMUNERAÇÃO, FÉRIAS/13º, RENDIMENTO LÍQUIDO...), com situação funcional, regime, jornada, referência, grau e datas; o ZIP traz o mesmo arquivo em CSV e TXT; 2026-05: ZIP com o consolidado e um arquivo por grupo (ativos, aposentados e pensionistas); o CSV vem sem linha de cabeçalho e o TXT, com o cabeçalho antigo de onze colunas; 2026-06: Dezenove colunas, com CPF parcial e os cabeçalhos do arquivo corrente (SITUAÇÃO DE DESLIGAMENTO, JORNADA, INGRESSO, NOMEAÇÃO) |
| Revisado em | 2026-12-14 |
| Versão do fetcher | 0.4.0 |

## Origem e coleta

- **Série antiga:** `https://www.transparencia.sp.gov.br/PortalTransparencia-Report/historico/remuneracao_<Mês>_<AAAA>.rar`, um RAR por mês de 2012-06 a 2023-03. No bruto: `remuneracao-rar/remuneracao-rar_<AAAA-MM>@<AAAAMMDD>.rar`. Ler RAR exige o extra `rar` do pacote e a biblioteca `libarchive` do sistema.
- **Histórico:** ZIP mensal baixado de `https://www.transparencia.sp.gov.br/Remuneracao/downloadhistorico`. No bruto: `remuneracao-historico/remuneracao-historico_<AAAA-MM>@<AAAAMMDD>.zip`.
- **Corrente:** `https://www.transparencia.sp.gov.br/Remuneracao/Download?arquivo=Remuneracao.csv`. No bruto: `remuneracao-corrente/remuneracao-corrente@<AAAAMMDD>.csv`; o arquivo não traz coluna de mês de referência, por isso o fetcher usa o mês da data de coleta (`Last-Modified`) como partição.
- **Dicionário:** planilha Excel do portal, guardada no bruto como `_documentacao/dicionario_remuneracao@<AAAAMMDD>.xlsx` e não convertida; o conversor ignora arquivos em `_documentacao/` e arquivos "leia-me".
- **Acervo derivado (Parquet antigo):** arquivos históricos em `remuneracao-derivados/remuneracao-derivados_<AAAA-MM>@<AAAAMMDD>.parquet`, marcados como `gemeo` no inventário quando o contêiner do mesmo mês existe.
- Cada ZIP ou RAR pode conter mais de um arquivo; o conversor lê os `.csv` e `.txt` e identifica o tipo de contêiner pela assinatura do arquivo, não pela extensão.

## Conteúdo

- Uma linha por pessoa e mês. Nas amostras conferidas há de 1,04 a 1,07 milhão de linhas por mês (2012-06: 1.054.395; 2023-04: 1.071.441; 2025-06: 1.037.234; 2025-07: 1.036.618).
- Cobertura conferida em 2026-12-14 pela listagem do bruto: série antiga de 2012-06 a 2023-03 (e, de 2023-04 a 2024-06, uma segunda cópia dos mesmos meses; veja "Cuidados de uso"); histórico de 2023-04 a 2026-06 (39 meses, sem lacuna); e o arquivo corrente (coletas de 2026-10-24 e 2026-11-26). A página do portal listava ZIPs até agosto de 2026 em 2026-11-09; os de 2026-07 e 2026-08 não constavam do bruto.
- Eras do cabeçalho (no lake as colunas são as mesmas em todas; a tabela de equivalência está em "Variáveis"). Conferidas pelo cabeçalho de todos os arquivos vigentes do bruto em 2026-12-14:
  1. **2012-06 a 2012-09 (RAR, 4 arquivos):** `NOME;CARGO;ORGAO;TOTDOMES;TOTBRUTO;TOTLIQ`, textos entre aspas, decimal com vírgula e sem separador de milhar.
  2. **2012-10 a 2016-05 (RAR, 44 arquivos):** os mesmos três totais com sufixo: `TOTMES_FINAL;TOTBRU_FINAL;TOTLIQ_FINAL`.
  3. **2016-06 e 2016-07 (RAR, 2 arquivos):** sete valores em cabeçalho abreviado, sem total bruto: `TOT_REMUN;TOT_FERIA13;TOT_PGEVEN;TOT_LIC_PRE;TOT_AB_PERM;TOT_REDUTOR;TOTLIQ_FINAL`.
  4. **2016-08 em diante:** cabeçalho por extenso, `REMUNERAÇÃO DO MÊS`, `FÉRIAS E 13º SALÁRIO`, `PAGAMENTOS EVENTUAIS`, `LICENÇA PRÊMIO INDENIZADA`, `ABONO PERMANÊNCIA & OUTRAS INDENIZAÇÕES`, `REDUTOR SALARIAL` e `TOTAL LIQUÍDO (R$)`. Até 2021-05 não há coluna de grupo (em 2019-06 e de 2019-09 a 2021-02, 19 meses, há uma coluna `SITUAÇÃO` com `ATIVOS`, `APOSENTADOS` e `PENSIONISTAS`, os valores que `GRUPO` passa a ter); de 2021-06 em diante há `GRUPO`. Sem CPF; decimal com vírgula e sem separador de milhar em 2023-04 (conferido em 2023-04 e 2025-06 quanto às colunas).
  5. **2025-07 a 2026-05 (ZIP):** dezoito colunas com cabeçalhos renomeados e milhar com ponto (`1.400,00`). O ZIP traz `Remuneracao.csv` e `Remuneracao.txt` idênticos byte a byte (conferido em 2025-07).
  6. **2026-05 (ZIP):** além do consolidado, um arquivo por grupo (`RemuneracaoAtivos`, `RemuneracaoAposentados`, `RemuneracaoPensionistas`), cada um em CSV e TXT. O CSV vem **sem linha de cabeçalho** (a primeira linha já é um registro, com as dezoito colunas da era anterior); o `RemuneracaoAtivos.txt` traz o cabeçalho antigo de onze colunas sobre linhas de dezoito e difere do CSV.
  7. **2026-06 em diante (ZIP) e arquivo corrente:** dezenove colunas, com CPF parcial e os cabeçalhos `SITUAÇÃO DE DESLIGAMENTO`, `JORNADA`, `INGRESSO` e `NOMEAÇÃO`; o ZIP de 2026-06 também traz o consolidado e um arquivo por grupo, em CSV e TXT idênticos.
- O dicionário oficial do portal (planilha Excel) descreve, por denominação: Nome, CPF, Situação Funcional, Grupo Funcional, Cargo/Função, Regime de Contratação, Data de Ingresso, Data de Nomeação do Cargo, Jornada de Trabalho, Referência, Grau, Lotação, Cargo/Função Origem, Regime de Contratação Origem, Referência Origem, Grau Origem, Órgão/Entidade, Órgão Origem, Motivo do Desligamento, Data de Desligamento, Data de Início da Pensão, Data de Ingresso do Servidor Principal, Férias e 13º Salário, Pagamentos Eventuais, Licença Prêmio Indenizada, Abono Permanência & Outras Indenizações, Redutor Salarial, Remuneração Bruta e Remuneração Líquida. Nem toda denominação aparece nos arquivos que o fetcher converte (por exemplo, Lotação e os campos "Origem").

## Variáveis

A tabela deriva do contrato de colunas do fetcher. As descrições seguem o dicionário de dados oficial do portal (planilha Excel, coletada em 2026-10-30) e a conferência dos arquivos; onde o dicionário não define o campo, a descrição diz que a fonte não o define. O lake grava as mesmas 21 colunas, na mesma ordem e com o mesmo tipo (texto, data ou `decimal(18,2)`), em todo arquivo: onde a era do arquivo não publica uma coluna, ela vem nula. A coluna "Período" é a cobertura de valores não nulos da coluna. Os nomes de cabeçalho de cada era (coluna "Na fonte") são levados ao nome do lake; a fonte não publica tabela de equivalência, e as da coluna "Na fonte" vêm do nome do cabeçalho e, nos totais da série antiga, dos valores por pessoa entre meses vizinhos (veja "Cuidados de uso").

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `nome_servidor` | `NOME` | texto | Nome completo do servidor, aposentado ou pensionista, como a fonte publica, sem os espaços de preenchimento das pontas. | — | 2012-06 a 2026-11 |
| `cpf` | `CPF` | texto | CPF do servidor, parcialmente mascarado pela fonte (formato ***.999.999-**), exatamente como publicado. Só existe no arquivo corrente e a partir de 2026-06; nulo nos demais meses. | — | 2026-06 a 2026-11 |
| `nome_cargo` | `CARGO` | texto | Cargo ou função atual do servidor conforme o cadastro funcional, como a fonte publica. | — | 2012-06 a 2026-11 |
| `nome_orgao` | `ORGAO` / `ORGÃO` / `ÓRGÃO` | texto | Órgão ou entidade ao qual o servidor está vinculado, como a fonte publica (texto livre, sem código). | — | 2012-06 a 2026-11 |
| `grupo_funcional` | `GRUPO` / `SITUAÇÃO` | texto | Grupo funcional: ATIVOS, APOSENTADOS e PENSIONISTAS até 2025-06; ATIVOS, APOSENTADO e PENSIONISTA de 2025-07 em diante, sem uniformizar a grafia. Vem do cabeçalho SITUAÇÃO em 2019-06 e de 2019-09 a 2021-02 (os mesmos valores); nulo de 2012-06 a 2019-05, em 2019-07 e 2019-08 e de 2021-03 a 2021-05, sem a coluna. | — | 2019-06 a 2026-11 |
| `situacao_funcional` | `SITUAÇÃO FUNCIONAL` / `SITUAÇÃO DE DESLIGAMENTO` | texto | Situação funcional do servidor no órgão (por exemplo, EM EXERCICIO NORMAL DE TRABALHO, APOSENTADORIA). O cabeçalho SITUAÇÃO DE DESLIGAMENTO, do arquivo corrente e de 2026-06 em diante, traz os mesmos valores. Só existe de 2025-07 em diante; nulo antes e em parte das linhas. | — | 2025-07 a 2026-11 |
| `regime_contratacao` | `REGIME DE CONTRATAÇÃO` | texto | Regime jurídico ao qual o servidor está vinculado (por exemplo, TITULAR DE CARGO EFETIVO, ADMITIDO C.L.T.). Só existe de 2025-07 em diante; nulo antes e em parte das linhas. | — | 2025-07 a 2026-11 |
| `jornada_trabalho` | `JORNADA DE TRABALHO` / `JORNADA` | texto | Carga horária informada pelo órgão, em texto com zeros à esquerda (por exemplo, 40, 08, 00), como a fonte publica. Só existe de 2025-07 em diante; nulo antes. | — | 2025-07 a 2026-11 |
| `referencia_salarial` | `REFERENCIA` / `REFERÊNCIA` | texto | Referência salarial do cargo atual, em texto com zeros à esquerda (por exemplo, 0000000001). Só existe de 2025-07 em diante; nulo antes e na maior parte das linhas. | — | 2025-07 a 2026-11 |
| `grau` | `GRAU` | texto | Grau do cargo atual (por exemplo, C, M, 1), como a fonte publica. Só existe de 2025-07 em diante; nulo antes e na maior parte das linhas. | — | 2025-07 a 2026-11 |
| `data_ingresso` | `DATA DE INGRESSO` / `INGRESSO` | data | Data em que o servidor ingressou no serviço público estadual. Só existe de 2025-07 em diante; nulo antes e em parte das linhas. | — | 2025-07 a 2026-11 |
| `data_nomeacao_cargo` | `DATA DE NOMEAÇÃO NO CARGO` / `NOMEAÇÃO` / `NOMEACAO` | data | Data de nomeação do servidor no cargo atual. Só existe de 2025-07 em diante; nulo antes e em parte das linhas. | — | 2025-07 a 2026-11 |
| `valor_remuneracao_mes` | `REMUNERAÇÃO DO MÊS` / `REMUNERAÇÃO` / `TOT_REMUN` | decimal | Remuneração do mês, sem o abono de permanência e sem o redutor, que têm coluna própria. Vem de TOT_REMUN em 2016-06 e 2016-07; nulo antes de 2016-06, quando a fonte publicava só os totais da série antiga. | R$ | 2016-06 a 2026-11 |
| `valor_remuneracao_mes_com_abono_e_redutor` | `TOTDOMES` / `TOTMES_FINAL` | decimal | Total do mês da série antiga (2012-06 a 2016-05): inclui o abono de permanência e já vem descontado do redutor do teto, por isso não é a remuneração do mês. A fonte não define o campo; nulo a partir de 2016-06. | R$ | 2012-06 a 2016-05 |
| `valor_ferias_13o_salario` | `FÉRIAS E 13º SALÁRIO` / `FÉRIAS/13º` / `TOT_FERIA13` | decimal | Parcelas de férias, com acréscimos e abono, e de 13º salário, com antecipações. Vem de TOT_FERIA13 em 2016-06 e 2016-07; nulo antes de 2016-06. | R$ | 2016-06 a 2026-11 |
| `valor_pagamentos_eventuais` | `PAGAMENTOS EVENTUAIS` / `TOT_PGEVEN` | decimal | Pagamentos eventuais, como bonificação por resultados, participação nos resultados, pagamentos atrasados e correção monetária. Vem de TOT_PGEVEN em 2016-06 e 2016-07; nulo antes de 2016-06. | R$ | 2016-06 a 2026-11 |
| `valor_licenca_premio_indenizada` | `LICENÇA PRÊMIO INDENIZADA` / `LICENÇA PRÊMIO` / `TOT_LIC_PRE` | decimal | Parcelas remuneratórias da licença prêmio indenizada. Vem de TOT_LIC_PRE em 2016-06 e 2016-07; nulo antes de 2016-06. | R$ | 2016-06 a 2026-11 |
| `valor_abono_permanencia_outras_indenizacoes` | `ABONO PERMANÊNCIA & OUTRAS INDENIZAÇÕES` / `ABONO PERMANÊNCIA` / `TOT_AB_PERM` | decimal | Abono de permanência e parcelas de caráter indenizatório (auxílio transporte, ajuda de custo, auxílio alimentação, entre outras). Vem de TOT_AB_PERM em 2016-06 e 2016-07; nulo antes de 2016-06. | R$ | 2016-06 a 2026-11 |
| `valor_redutor_salarial` | `REDUTOR SALARIAL` / `REDUTOR` / `TOT_REDUTOR` | decimal | Valor do redutor salarial aplicado para cumprir o teto, como a fonte publica (sinal conforme a fonte). Vem de TOT_REDUTOR em 2016-06 e 2016-07; nulo antes de 2016-06. | R$ | 2016-06 a 2026-11 |
| `valor_total_bruto` | `TOTBRUTO` / `TOTBRU_FINAL` | decimal | Total bruto da série antiga (2012-06 a 2016-05). A fonte não define o campo; nulo a partir de 2016-06. | R$ | 2012-06 a 2016-05 |
| `valor_total_liquido` | `TOTAL LIQUÍDO (R$)` / `RENDIMENTO LÍQUIDO` / `TOTLIQ` / `TOTLIQ_FINAL` | decimal | Remuneração líquida do mês: valor após as deduções obrigatórias e os demais descontos. Presente em todas as eras (TOTLIQ e TOTLIQ_FINAL na série antiga, RENDIMENTO LÍQUIDO de 2025-07 a 2026-05). | R$ | 2012-06 a 2026-11 |

`ano` e `mes` não são colunas do arquivo: são as partições (inteiros; `mes` de 1 a 12) e vêm do nome do arquivo bruto.

## No lake

- Dataset `transparencia-sp/remuneracao`, particionado por `ano` e `mes`; um Parquet por arquivo bruto e membro.
- `ano` e `mes` vêm do nome do arquivo bruto (`..._2024-05@...`). Só o arquivo corrente, que não traz mês no conteúdo, usa o mês da data de coleta. Arquivo sem período no nome e que não é o corrente conta como erro e não é convertido.
- **Parquet tipado, com contrato de colunas.** Todo Parquet tem as mesmas 21 colunas (tabela "Variáveis"), na mesma ordem e com o mesmo tipo. O contrato (`contratos/remuneracao.columns.toml`, empacotado com o fetcher) casa o cabeçalho de cada era com a coluna do lake (`nome_na_fonte`, ignorando caixa, acento, espaço e pontuação) e preenche com nulo tipado o que a era não publica. **Uma coluna do arquivo que o contrato não declara faz a conversão do arquivo falhar**, com o nome da coluna na mensagem (antes ela era gravada como texto, com o nome normalizado).
- **Nomes antigos e novos** (lake gerado até a versão 0.4.0 → contrato; os outros nomes não mudam: `cpf`, `situacao_funcional`, `grau`): `nome` → `nome_servidor`; `cargo` → `nome_cargo`; `orgao` → `nome_orgao`; `grupo` → `grupo_funcional`; `regime_de_contratacao` → `regime_contratacao`; `jornada_de_trabalho` → `jornada_trabalho`; `referencia` → `referencia_salarial`; `data_de_ingresso` → `data_ingresso`; `data_de_nomeacao_no_cargo` → `data_nomeacao_cargo`; `remuneracao_do_mes` → `valor_remuneracao_mes`; `remuneracao_do_mes_com_abono_e_redutor` → `valor_remuneracao_mes_com_abono_e_redutor`; `ferias_e_13o_salario` → `valor_ferias_13o_salario`; `pagamentos_eventuais` → `valor_pagamentos_eventuais`; `licenca_premio_indenizada` → `valor_licenca_premio_indenizada`; `abono_permanencia_outras_indenizacoes` → `valor_abono_permanencia_outras_indenizacoes`; `redutor_salarial` → `valor_redutor_salarial`; `total_bruto` → `valor_total_bruto`; `total_liquido_r` → `valor_total_liquido`. Um lake antigo precisa ser reconstruído (reconverter por cima misturaria colunas antigas e novas).
- Todo o conteúdo é lido como texto, **sem os espaços das pontas** (texto em branco vira nulo), e depois tipado pelo contrato. As nove colunas de valores em reais são `decimal(18,2)` (milhar com ponto e vírgula decimal, como a fonte publica; valor exato, sem arredondar); `data_ingresso` e `data_nomeacao_cargo` são `date` (`DD/MM/AAAA`). O resto é `string`, inclusive `cpf` (mascarado como a fonte publica, sem alteração), `referencia_salarial`, `grau` e `jornada_trabalho` (zeros à esquerda preservados).
- **Falha de conversão.** Um valor que não converte para o tipo da coluna vira nulo se não passar de 0,1% das linhas do arquivo (a contagem por coluna vai para o aviso da conversão e para `quantilica.cast_nulls` no rodapé do Parquet); acima disso o arquivo falha, com a coluna, a contagem e exemplos. Nos 191 arquivos de 2012-06 a 2026-11 só há uma data inválida da fonte, `51/60/ 202` em `data_ingresso` (5 linhas, de 2026-04 e 2026-05), que vira nulo; os valores em reais convertem todos.
- Decodificação: RAR em Latin-1; ZIP e CSV em UTF-8 (com BOM), com recurso a cp1252.
- CSV sem linha de cabeçalho (2026-05): com dezoito campos, vale o cabeçalho de 2025-07; em outra largura o arquivo dá erro.
- Linhas com campos a mais que o cabeçalho (texto com `;` embutido) têm os campos excedentes unidos à última coluna; nenhuma linha é descartada.
- Arquivo só com cabeçalho não gera Parquet.
- **Membro repetido no ZIP:** quando o ZIP traz o mesmo arquivo em `.csv` e `.txt` (`Remuneracao.csv` e `Remuneracao.txt`), só o `.csv` é lido; o `.txt` não vira saída (os dois dariam a mesma chave). Se o conteúdo dos dois difere (CRC do ZIP), a conversão avisa e vale o `.csv`.
- Revisão do conversor (3): cada Parquet traz a revisão com que foi gravado; um lake de revisão anterior (colunas em texto, nomes sem o contrato, meses repetidos) é reconvertido no build seguinte, sem `--force`.

## Cuidados de uso

- **Totais da série antiga e a remuneração do mês.** `TOTDOMES` e `TOTMES_FINAL` (2012-06 a 2016-05) vão para `valor_remuneracao_mes_com_abono_e_redutor`, e `valor_remuneracao_mes` fica nula antes de 2016-06: os dois conceitos são diferentes. A evidência é por pessoa (nome único nos dois meses, 883.812 pessoas em 2016-05 e 2016-06): entre as 14.828 com redutor em 2016-06, 94,5% têm `TOTMES_FINAL` de 2016-05 igual a `TOT_REMUN` + `TOT_AB_PERM` + `TOT_REDUTOR`, e só 0,4% igual a `TOT_REMUN`; sem abono nem redutor (549.032 pessoas) os dois valem 82,1%. `TOT_REMUN` (2016-06 e 2016-07) já tem a definição de `valor_remuneracao_mes`: em 2016-07 e 2016-08, entre as 14.928 pessoas com redutor, 92,9% têm `TOT_REMUN` igual a `REMUNERAÇÃO DO MÊS` (e nenhuma igual a `TOT_REMUN` + `TOT_REDUTOR`); o redutor vai de `TOT_REDUTOR` a `REDUTOR SALARIAL` igual em 92,8% das 14.928 pessoas que têm redutor. `TOTBRUTO`/`TOTBRU_FINAL` vão para `valor_total_bruto` pelo nome; a fonte não os define e a conta por pessoa não fechou (não é `TOT_REMUN` + parcelas), então trate-os como informados pela fonte. O líquido (`TOTLIQ`, `TOTLIQ_FINAL` e `TOTAL LIQUÍDO (R$)`) segue o mesmo nome entre eras e a taxa de pessoas com o mesmo valor entre meses vizinhos fica na mesma faixa dentro e fora da troca de cabeçalho (31% a 37%). Não há `valor_total_bruto` depois de 2016-05, e as parcelas (`valor_ferias_13o_salario` a `valor_redutor_salarial`) são nulas antes de 2016-06.
- **`situacao_funcional` na coluna `SITUAÇÃO DE DESLIGAMENTO`.** O arquivo corrente e os ZIPs de 2026-06 em diante trazem esse cabeçalho no lugar de `SITUAÇÃO FUNCIONAL`, com os mesmos valores; o lake grava os dois em `situacao_funcional`. Já a coluna `SITUAÇÃO` de 2019-06 e de 2019-09 a 2021-02 traz o grupo (`ATIVOS`, `APOSENTADOS`, `PENSIONISTAS`) e vai para `grupo_funcional`, não para `situacao_funcional`.
- **Coluna de valor e significado.** Na série antiga, `valor_remuneracao_mes_com_abono_e_redutor`, `valor_total_bruto` e `valor_total_liquido` não têm definição na fonte. Na amostra de 2012-06, o líquido é maior que o bruto em 189 linhas; não trate `valor_total_bruto` como teto de `valor_total_liquido` sem checar.
- **Valores negativos e extremos.** No arquivo corrente (primeiros 60 MB, amostra) há `valor_total_liquido` de −35.112,20 e máximos de 202.136,83 em `valor_remuneracao_mes`. A conversão não corrige valores.
- **Linhas repetidas.** Há linhas inteiramente idênticas dentro do mesmo mês nas amostras conferidas (223 em 2012-06, 241 em 2023-04, 138 em 2025-07). Os arquivos não trazem identificador de pessoa e o CPF só vem no arquivo corrente e de 2026-06 em diante; por isso o dataset não tem chave única declarada. Não conte linhas como pessoas distintas sem tratar duplicatas e homônimos.
- **O ZIP de 2026-05 traz cada linha em dobro.** Em `Remuneracao.csv` de 2026-05, 1.030.373 das 2.060.940 linhas são distintas, e quase todas aparecem exatamente duas vezes; o de 2026-06 (1.028.812 linhas, 1.028.716 distintas) não tem o problema. O lake espelha o que a fonte publicou.
- **Cada mês entra uma vez só** (até a versão 0.5.3 os dois casos abaixo saíam repetidos no lake). (1) De 2023-04 a 2024-06 (15 meses) a fonte tem o mês na série RAR e no ZIP do histórico, com as mesmas linhas (conferido nos 15 meses); vale o ZIP do histórico, e o RAR só é lido se o histórico do mês faltar ou falhar. (2) Nos ZIPs de 2026-05, 2026-06 e 2026-10 há o consolidado e um arquivo por grupo (em 2026-06: 1.028.812 = 500.266 + 381.187 + 147.359 linhas); vale o consolidado, desde que a soma das linhas dos três grupos seja a dele. Se não for, os quatro são gravados e a conversão avisa.
- **Arquivo com o conteúdo de outro mês.** O RAR de 2018-03 republicado em 2024-09-03 é cópia do de 2017-03 (o membro é de 2017-04-13). O conversor recusa o contêiner cujo conteúdo tem data anterior ao primeiro dia do mês do nome, avisa e usa a versão anterior do mesmo arquivo, se o bruto a tiver (a de 2018-05-10 tem 1.078.798 linhas); sem ela o mês fica sem Parquet. Nos demais 185 contêineres o conteúdo é de pelo menos 35 dias depois do início do mês.
- **Valores do grupo mudam de grafia.** `APOSENTADOS` e `PENSIONISTAS` (plural) até 2025-06; `APOSENTADO` e `PENSIONISTA` (singular) de 2025-07 em diante e no corrente (2025-06 e 2025-07 conferidos); o lake não uniformiza.
- **Arquivos truncados ou com linha curta na série antiga.** O RAR de 2018-09 está truncado na fonte: tem 995.171 linhas contra 1,07 a 1,08 milhão nos meses vizinhos (2018-08: 1.068.527; 2018-10: 1.079.721) e a última linha vem com 4 de 10 campos. Em 2018-06 uma linha tem 9 de 10 campos e os valores escorregam de coluna (um `nome_orgao` com valor em reais). Linha com menos campos que o cabeçalho completa com nulo; o conversor não a descarta nem a corrige.
- **Mês do arquivo corrente.** O arquivo corrente não traz mês de referência; o lake usa o mês da data de coleta. Não conferi que o conteúdo corresponda a esse mês. Quando o mês fechado sai no histórico, prefira o histórico.
- **Cobertura.** O bruto tem o histórico de 2023-04 a 2026-06 sem lacuna (39 meses, conferido em 2026-12-14); a página do portal listava ZIPs até agosto de 2026 em 2026-11-09, e os de 2026-07 e 2026-08 não constavam do bruto nessa data.
- **Dado pessoal.** Os arquivos trazem nome e remuneração por servidor, publicados pelo próprio portal; o CPF vem parcialmente mascarado. Use conforme a legislação de proteção de dados.
- Conferências feitas em 2026-11-09 (com o fetcher 0.2.2, sobre amostras de 2012-06, 2023-04, 2025-06, 2025-07 e dos primeiros 60 MB do arquivo corrente de 2026-10-24) e em 2026-12-14 (cabeçalhos de todos os arquivos vigentes do bruto, linhas e CRC dos ZIPs de 2025-07, 2026-05 e 2026-06 e conversão de arquivos reais de 2012-10, 2019-10 e 2025-07 com o conversor novo, sem diferença de valor além dos nomes e dos espaços).

## Exemplos

Remuneração líquida média e quantidade de linhas por grupo em abril de 2023, sobre a série do histórico:

```python
import polars as pl

rem = pl.scan_parquet(
    "lake/transparencia-sp/remuneracao/**/*.parquet", hive_partitioning=True
)
por_grupo = (
    rem.filter((pl.col("ano") == 2023) & (pl.col("mes") == 4))
    .unique()  # descarta linhas inteiramente repetidas
    .group_by("grupo_funcional")
    .agg(
        pl.len().alias("linhas"),
        pl.col("valor_total_liquido").mean().alias("liquido_medio"),
    )
    .sort("linhas", descending=True)
    .collect()
)
```

Servidores ativos de 2025-07 por ano de ingresso (`data_ingresso` é `date`; só existe de 2025-07 em diante) e soma exata da remuneração do mês (`decimal`):

```python
ingresso = (
    rem.filter((pl.col("ano") == 2025) & (pl.col("mes") == 7))
    .filter(pl.col("grupo_funcional") == "ATIVOS")
    .group_by(pl.col("data_ingresso").dt.year().alias("ano_ingresso"))
    .agg(pl.len().alias("linhas"), pl.col("valor_remuneracao_mes").sum().alias("total"))
    .sort("ano_ingresso")
    .collect()
)
```

## Referências

- Página de remuneração do portal: https://www.transparencia.sp.gov.br/Remuneracao
- Dicionário de dados do portal: https://www.transparencia.sp.gov.br/Dicionarios/Dicionario%20de%20dados%20-%20Remuneracao.xlsx
- Licença Creative Commons 4.0 (CC BY 4.0), linkada no rodapé do portal: https://creativecommons.org/licenses/by/4.0/deed.pt-br
