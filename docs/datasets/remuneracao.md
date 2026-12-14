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
    remuneracao_do_mes: R$
    remuneracao_do_mes_com_abono_e_redutor: R$
    ferias_e_13o_salario: R$
    pagamentos_eventuais: R$
    licenca_premio_indenizada: R$
    abono_permanencia_outras_indenizacoes: R$
    redutor_salarial: R$
    total_bruto: R$
    total_liquido_r: R$
  dados_pessoais:
    - {coluna: nome, categoria: "nome completo do servidor"}
    - {coluna: cpf, categoria: "CPF, parcialmente mascarado pela fonte (só no arquivo corrente e a partir de 2026-06)"}
    - {coluna: data_de_ingresso, categoria: "data de ingresso no serviço público, associada ao nome"}
    - {coluna: data_de_nomeacao_no_cargo, categoria: "data de nomeação, associada ao nome"}
    - {coluna: remuneracao_do_mes, categoria: "remuneração nominal (e demais colunas de valores por servidor)"}
    - {coluna: remuneracao_do_mes_com_abono_e_redutor, categoria: "remuneração nominal da série antiga (e demais colunas de valores por servidor)"}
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
| Unidades de medida | `remuneracao_do_mes`: R$; `remuneracao_do_mes_com_abono_e_redutor`: R$; `ferias_e_13o_salario`: R$; `pagamentos_eventuais`: R$; `licenca_premio_indenizada`: R$; `abono_permanencia_outras_indenizacoes`: R$; `redutor_salarial`: R$; `total_bruto`: R$; `total_liquido_r`: R$ |
| Dados pessoais | `nome` (nome completo do servidor); `cpf` (CPF, parcialmente mascarado pela fonte (só no arquivo corrente e a partir de 2026-06)); `data_de_ingresso` (data de ingresso no serviço público, associada ao nome); `data_de_nomeacao_no_cargo` (data de nomeação, associada ao nome); `remuneracao_do_mes` (remuneração nominal (e demais colunas de valores por servidor)); `remuneracao_do_mes_com_abono_e_redutor` (remuneração nominal da série antiga (e demais colunas de valores por servidor)) |
| Eras | 2012-06: Série antiga (RAR): seis colunas, sem grupo; valores TOTDOMES, TOTBRUTO e TOTLIQ; 2012-10: Os mesmos três totais com o sufixo _FINAL (TOTMES_FINAL, TOTBRU_FINAL, TOTLIQ_FINAL), até 2016-05; 2016-06: Sete valores em cabeçalho abreviado (TOT_REMUN, TOT_FERIA13, TOT_PGEVEN, TOT_LIC_PRE, TOT_AB_PERM, TOT_REDUTOR, TOTLIQ_FINAL), sem total bruto; só 2016-06 e 2016-07; 2016-08: Cabeçalho por extenso (REMUNERAÇÃO DO MÊS, FÉRIAS E 13º SALÁRIO... TOTAL LÍQUIDO (R$)), dez colunas, sem grupo; de 2019-06 a 2021-02 19 meses (2019-06 e 2019-09 a 2021-02) trazem a coluna SITUAÇÃO, com os valores de GRUPO; 2021-06: Onze colunas, com GRUPO (ATIVOS, APOSENTADOS, PENSIONISTAS); o ZIP mensal a partir de 2023-04 mantém o mesmo cabeçalho, sem CPF; 2025-07: ZIP mensal com dezoito colunas e nomes de cabeçalho novos (REMUNERAÇÃO, FÉRIAS/13º, RENDIMENTO LÍQUIDO...), com situação funcional, regime, jornada, referência, grau e datas; o ZIP traz o mesmo arquivo em CSV e TXT; 2026-05: ZIP com o consolidado e um arquivo por grupo (ativos, aposentados e pensionistas); o CSV vem sem linha de cabeçalho e o TXT, com o cabeçalho antigo de onze colunas; 2026-06: Dezenove colunas, com CPF parcial e os cabeçalhos do arquivo corrente (SITUAÇÃO DE DESLIGAMENTO, JORNADA, INGRESSO, NOMEAÇÃO) |
| Revisado em | 2026-12-14 |
| Versão do fetcher | 0.4.0 |

## Origem e coleta

- **Série antiga:** `https://www.transparencia.sp.gov.br/PortalTransparencia-Report/historico/remuneracao_<Mês>_<AAAA>.rar`, um RAR por mês de 2012-06 a 2023-03. No bruto: `remuneracao_rar_<AAAA-MM>@<AAAAMMDD>.rar`. Ler RAR exige o extra `rar` do pacote e a biblioteca `libarchive` do sistema.
- **Histórico:** ZIP mensal baixado de `https://www.transparencia.sp.gov.br/Remuneracao/downloadhistorico`. No bruto: `remuneracao_<AAAA-MM>@<AAAAMMDD>.zip`.
- **Corrente:** `https://www.transparencia.sp.gov.br/Remuneracao/Download?arquivo=Remuneracao.csv`. No bruto: `remuneracao_corrente@<AAAAMMDD>.csv`; o arquivo não traz coluna de mês de referência, por isso o fetcher usa o mês da data de coleta (`Last-Modified`) como partição.
- **Dicionário:** planilha Excel do portal, guardada no bruto como `dicionario_remuneracao@<AAAAMMDD>.xlsx` e não convertida; o conversor ignora esse arquivo e arquivos "leia-me".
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

As descrições vêm do dicionário de dados oficial do portal (planilha Excel, coletada em 2026-10-30). Onde o dicionário não traz o campo, a coluna diz "não informado pela fonte". O lake grava as mesmas 21 colunas, na mesma ordem e com o mesmo tipo, em todo arquivo: onde a era do arquivo não publica uma coluna, ela vem nula. Os nomes de cabeçalho de cada era (coluna "Na fonte") são levados ao nome do lake; a fonte não publica tabela de equivalência, e as da coluna "Na fonte" vêm do nome do cabeçalho e, nos totais da série antiga, dos valores por pessoa entre meses vizinhos (veja "Cuidados de uso").

| Coluna no lake | Na fonte | Tipo | Descrição | Unidade / códigos | Período |
|---|---|---|---|---|---|
| `nome` | `NOME` | texto | Nome completo do servidor conforme registro funcional. O lake grava sem os espaços de preenchimento que o portal acrescenta à direita (2025-07 em diante) | — | todo |
| `cpf` | `CPF` | texto | CPF do servidor, exibido parcialmente por motivos de segurança (formato `***.999.999-**` na amostra) | — | só no arquivo corrente e de 2026-06 em diante |
| `cargo` | `CARGO` | texto | Cargo ou função atual do servidor conforme cadastro funcional | — | todo |
| `orgao` | `ORGAO` / `ORGÃO` | texto | Órgão ao qual o servidor está atualmente vinculado | — | todo |
| `grupo` | `GRUPO` (em 2019-06 e de 2019-09 a 2021-02, `SITUAÇÃO`) | texto | Grupo funcional (ativo, aposentado, pensionista). Valores conferidos: `ATIVOS`, `APOSENTADOS`, `PENSIONISTAS` até 2025-06; `ATIVOS`, `APOSENTADO`, `PENSIONISTA` de 2025-07 em diante e no corrente (a troca cai exatamente em 2025-07). O lake não uniformiza a grafia | texto | 2019-06, 2019-09 a 2021-02 (vindo de `SITUAÇÃO`) e 2021-06 em diante; nulo nos demais meses |
| `situacao_funcional` | `SITUAÇÃO FUNCIONAL`; `SITUAÇÃO DE DESLIGAMENTO` no arquivo corrente e de 2026-06 em diante | texto | Situação funcional atual do servidor no órgão (ex.: `EM EXERCICIO NORMAL DE TRABALHO`, `APOSENTADORIA`, `AFASTAMENTO SEM PREJ VCTO`); nulo para parte das linhas. O cabeçalho `SITUAÇÃO DE DESLIGAMENTO` tem os mesmos valores e quase a mesma distribuição de `SITUAÇÃO FUNCIONAL` (conferido em 2025-07 e 2026-11: 11 e 10 valores distintos, os mais frequentes iguais); o dicionário tem "Situação Funcional" e "Motivo do Desligamento" e não diz a qual dos dois esse cabeçalho corresponde | texto | 2025-07 em diante |
| `regime_de_contratacao` | `REGIME DE CONTRATAÇÃO` | texto | Regime jurídico ao qual o servidor está vinculado (ex.: `TITULAR DE CARGO EFETIVO`, `ADMITIDO C.L.T.`); nulo para parte das linhas | texto | 2025-07 em diante |
| `jornada_de_trabalho` | `JORNADA DE TRABALHO`; `JORNADA` no arquivo corrente e de 2026-06 em diante | texto | Carga horária do servidor informada pelo órgão (texto com zeros à esquerda, ex.: `40`, `08`, `00`) | horas, conforme o órgão | 2025-07 em diante |
| `referencia` | `REFERENCIA` / `REFERÊNCIA` | texto | Referência salarial do cargo atual do servidor (texto com zeros à esquerda, ex.: `0000000001`); nulo para a maior parte das linhas | — | 2025-07 em diante |
| `grau` | `GRAU` | texto | Grau do cargo atual do servidor (ex.: `C`, `M`, `1`); nulo para a maior parte das linhas | — | 2025-07 em diante |
| `data_de_ingresso` | `DATA DE INGRESSO`; `INGRESSO` no arquivo corrente e de 2026-06 em diante | texto | Data em que o servidor ingressou no serviço público estadual, em `DD/MM/AAAA`, sem conversão para data | — | 2025-07 em diante |
| `data_de_nomeacao_no_cargo` | `DATA DE NOMEAÇÃO NO CARGO`; `NOMEAÇÃO` no arquivo corrente e de 2026-06 em diante | texto | Data de nomeação do servidor no cargo atual, em `DD/MM/AAAA`, sem conversão para data | — | 2025-07 em diante |
| `remuneracao_do_mes` | `REMUNERAÇÃO DO MÊS`; `REMUNERAÇÃO` (2025-07 a 2026-05); `TOT_REMUN` (2016-06 e 2016-07) | decimal | Remuneração do mês, **sem** o abono de permanência e **sem** o redutor (que têm coluna própria). O dicionário define "Remuneração Bruta" como a soma das parcelas remuneratórias do cargo efetivo, função ou cargo comissionado, gratificações e vantagens pecuniárias temporárias ou permanentes; ele não diz expressamente que esta coluna é a bruta. Nos cabeçalhos `TOT*` a fonte não define o campo | R$ | 2016-06 em diante (nulo antes) |
| `remuneracao_do_mes_com_abono_e_redutor` | `TOTDOMES` (2012-06 a 2012-09); `TOTMES_FINAL` (2012-10 a 2016-05) | decimal | Total do mês da série antiga. Não é a `remuneracao_do_mes`: por pessoa, `TOTMES_FINAL` de 2016-05 é `TOT_REMUN` + `TOT_AB_PERM` + `TOT_REDUTOR` de 2016-06, isto é, inclui o abono de permanência e já vem descontado do redutor do teto. A fonte não define o campo; `TOTDOMES` é tratado como o mesmo conceito pelo nome e pela sequência dos cabeçalhos (2012-09 para 2012-10) | R$ | 2012-06 a 2016-05 (nulo depois) |
| `ferias_e_13o_salario` | `FÉRIAS E 13º SALÁRIO`; `FÉRIAS/13º` (2025-07 a 2026-05); `TOT_FERIA13` (2016-06 e 2016-07) | decimal | Parcelas relativas a férias, inclusive acréscimos e abono, e 13º salário, inclusive antecipações | R$ | 2016-06 em diante (nulo antes) |
| `pagamentos_eventuais` | `PAGAMENTOS EVENTUAIS`; `TOT_PGEVEN` (2016-06 e 2016-07) | decimal | Bonificação por resultados, participação nos resultados, pagamentos atrasados por benefícios com vigência retroativa, correção monetária, reposições em geral, entre outros | R$ | 2016-06 em diante (nulo antes) |
| `licenca_premio_indenizada` | `LICENÇA PRÊMIO INDENIZADA`; `LICENÇA PRÊMIO` (2025-07 a 2026-05); `TOT_LIC_PRE` (2016-06 e 2016-07) | decimal | Parcelas remuneratórias relativas à licença prêmio indenizada | R$ | 2016-06 em diante (nulo antes) |
| `abono_permanencia_outras_indenizacoes` | `ABONO PERMANÊNCIA & OUTRAS INDENIZAÇÕES`; `ABONO PERMANÊNCIA` (2025-07 a 2026-05); `TOT_AB_PERM` (2016-06 e 2016-07) | decimal | Parcelas relativas a abono de permanência e de caráter indenizatório (adicional de transporte, auxílio transporte, ajuda de custo, auxílio ou diária alimentação, entre outras) | R$ | 2016-06 em diante (nulo antes) |
| `redutor_salarial` | `REDUTOR SALARIAL`; `REDUTOR` (2025-07 a 2026-05); `TOT_REDUTOR` (2016-06 e 2016-07) | decimal | Valor de eventual redutor salarial, para cumprimento do teto salarial | R$ | 2016-06 em diante (nulo antes) |
| `total_bruto` | `TOTBRUTO` (2012-06 a 2012-09); `TOTBRU_FINAL` (2012-10 a 2016-05) | decimal | Não informado pela fonte; o dicionário define "Remuneração Bruta" como a soma das parcelas do cargo efetivo, função ou cargo comissionado, gratificações e vantagens de caráter temporário ou permanente. Só existe nos arquivos até 2016-05 | R$ | 2012-06 a 2016-05 |
| `total_liquido_r` | `TOTAL LIQUÍDO (R$)`; `RENDIMENTO LÍQUIDO` (2025-07 a 2026-05); `TOTLIQ_FINAL` (2012-10 a 2016-07); `TOTLIQ` (2012-06 a 2012-09) | decimal | Remuneração líquida: valor após deduções obrigatórias e demais descontos do mês | R$ | todo |

`ano` e `mes` não são colunas do arquivo: são as partições (inteiros; `mes` de 1 a 12) e vêm do nome do arquivo bruto.

## No lake

- Dataset `transparencia-sp/remuneracao`, particionado por `ano` e `mes`; um Parquet por arquivo bruto e membro.
- `ano` e `mes` vêm do nome do arquivo bruto (`..._2024-05@...`). Só o arquivo corrente, que não traz mês no conteúdo, usa o mês da data de coleta. Arquivo sem período no nome e que não é o corrente conta como erro e não é convertido.
- **Esquema único:** todo Parquet tem as mesmas 21 colunas (tabela "Variáveis"), na mesma ordem. O conversor reconhece a era pelo cabeçalho do arquivo, renomeia as colunas dela para o nome canônico e preenche com nulo tipado o que ela não publica. Uma coluna que nenhuma era conhece é gravada com o nome normalizado, depois das 21 (nada se descarta).
- Os nomes de coluna são normalizados (minúsculas, sem acento, `_` no lugar de símbolos).
- Todo o conteúdo é lido como texto, **sem os espaços das pontas** (texto em branco vira nulo). Só as colunas de valores (as nove `Float64` da tabela) viram decimal: o conversor tira os pontos de milhar, troca a vírgula decimal por ponto e converte; um valor que não converte vira nulo, com aviso na conversão e a contagem por coluna.
- Datas (`data_de_ingresso`, `data_de_nomeacao_no_cargo`), `referencia`, `grau` e `jornada_de_trabalho` ficam como texto.
- Decodificação: RAR em Latin-1; ZIP e CSV em UTF-8 (com BOM), com recurso a cp1252.
- CSV sem linha de cabeçalho (2026-05): com dezoito campos, vale o cabeçalho de 2025-07; em outra largura o arquivo dá erro.
- Linhas com campos a mais que o cabeçalho (texto com `;` embutido) têm os campos excedentes unidos à última coluna; nenhuma linha é descartada.
- Arquivo só com cabeçalho não gera Parquet.
- **Membro repetido no ZIP:** quando o ZIP traz o mesmo arquivo em `.csv` e `.txt` (`Remuneracao.csv` e `Remuneracao.txt`), só o `.csv` é lido; o `.txt` não vira saída (os dois dariam a mesma chave). Se o conteúdo dos dois difere (CRC do ZIP), a conversão avisa e vale o `.csv`.
- Revisão do conversor: cada Parquet traz a revisão com que foi gravado; um lake de revisão anterior (nomes de colunas por era) é reconvertido no build seguinte, sem `--force`.

## Cuidados de uso

- **Totais da série antiga e a remuneração do mês.** `TOTDOMES` e `TOTMES_FINAL` (2012-06 a 2016-05) vão para `remuneracao_do_mes_com_abono_e_redutor`, e `remuneracao_do_mes` fica nula antes de 2016-06: os dois conceitos são diferentes. A evidência é por pessoa (nome único nos dois meses, 883.812 pessoas em 2016-05 e 2016-06): entre as 14.828 com redutor em 2016-06, 94,5% têm `TOTMES_FINAL` de 2016-05 igual a `TOT_REMUN` + `TOT_AB_PERM` + `TOT_REDUTOR`, e só 0,4% igual a `TOT_REMUN`; sem abono nem redutor (549.032 pessoas) os dois valem 82,1%. `TOT_REMUN` (2016-06 e 2016-07) já tem a definição de `remuneracao_do_mes`: em 2016-07 e 2016-08, entre as 14.928 pessoas com redutor, 92,9% têm `TOT_REMUN` igual a `REMUNERAÇÃO DO MÊS` (e nenhuma igual a `TOT_REMUN` + `TOT_REDUTOR`); o redutor vai de `TOT_REDUTOR` a `REDUTOR SALARIAL` igual em 92,8% das 14.928 pessoas que têm redutor. `TOTBRUTO`/`TOTBRU_FINAL` vão para `total_bruto` pelo nome; a fonte não os define e a conta por pessoa não fechou (não é `TOT_REMUN` + parcelas), então trate-os como informados pela fonte. O líquido (`TOTLIQ`, `TOTLIQ_FINAL` e `TOTAL LIQUÍDO (R$)`) segue o mesmo nome entre eras e a taxa de pessoas com o mesmo valor entre meses vizinhos fica na mesma faixa dentro e fora da troca de cabeçalho (31% a 37%). Não há `total_bruto` depois de 2016-05, e as parcelas (`ferias_e_13o_salario` a `redutor_salarial`) são nulas antes de 2016-06.
- **`situacao_funcional` na coluna `SITUAÇÃO DE DESLIGAMENTO`.** O arquivo corrente e os ZIPs de 2026-06 em diante trazem esse cabeçalho no lugar de `SITUAÇÃO FUNCIONAL`, com os mesmos valores; o lake grava os dois em `situacao_funcional`. Já a coluna `SITUAÇÃO` de 2019-06 e de 2019-09 a 2021-02 traz o grupo (`ATIVOS`, `APOSENTADOS`, `PENSIONISTAS`) e vai para `grupo`, não para `situacao_funcional`.
- **Coluna de valor e significado.** Na série antiga, `remuneracao_do_mes_com_abono_e_redutor`, `total_bruto` e `total_liquido_r` não têm definição na fonte. Na amostra de 2012-06, o líquido é maior que o bruto em 189 linhas; não trate `total_bruto` como teto de `total_liquido_r` sem checar.
- **Valores negativos e extremos.** No arquivo corrente (primeiros 60 MB, amostra) há `total_liquido_r` de −35.112,20 e máximos de 202.136,83 em `remuneracao_do_mes`. A conversão não corrige valores.
- **Linhas repetidas.** Há linhas inteiramente idênticas dentro do mesmo mês nas amostras conferidas (223 em 2012-06, 241 em 2023-04, 138 em 2025-07). Os arquivos não trazem identificador de pessoa e o CPF só vem no arquivo corrente e de 2026-06 em diante; por isso o dataset não tem chave única declarada. Não conte linhas como pessoas distintas sem tratar duplicatas e homônimos.
- **O ZIP de 2026-05 traz cada linha em dobro.** Em `Remuneracao.csv` de 2026-05, 1.030.373 das 2.060.940 linhas são distintas, e quase todas aparecem exatamente duas vezes; o de 2026-06 (1.028.812 linhas, 1.028.716 distintas) não tem o problema. O lake espelha o que a fonte publicou.
- **Mesmo mês em mais de um arquivo do lake (a conversão ainda grava os dois).** (1) De 2023-04 a 2024-06 (15 meses) o bruto tem o mês na série RAR e no ZIP do histórico, com o mesmo número de linhas, e a partição tem os dois Parquets (`remuneracao_rar_AAAA-MM__...` e `remuneracao_AAAA-MM__...`). (2) Em 2026-05 e 2026-06 o ZIP traz o consolidado e um arquivo por grupo; o consolidado é a soma dos três (em 2026-06: 1.028.812 = 500.266 + 381.187 + 147.359 linhas), então as quatro saídas de cada um desses meses repetem as mesmas pessoas. Ao somar ou contar, escolha uma só delas por mês (por exemplo, filtrando pelo nome do arquivo de origem no rodapé do Parquet, `quantilica.origin_file`).
- **Valores do grupo mudam de grafia.** `APOSENTADOS` e `PENSIONISTAS` (plural) até 2025-06; `APOSENTADO` e `PENSIONISTA` (singular) de 2025-07 em diante e no corrente (2025-06 e 2025-07 conferidos); o lake não uniformiza.
- **Arquivos truncados ou com linha curta na série antiga.** O RAR de 2018-09 está truncado na fonte: tem 995.171 linhas contra 1,07 a 1,08 milhão nos meses vizinhos (2018-08: 1.068.527; 2018-10: 1.079.721) e a última linha vem com 4 de 10 campos. Em 2018-06 uma linha tem 9 de 10 campos e os valores escorregam de coluna (um `orgao` com valor em reais). Linha com menos campos que o cabeçalho completa com nulo; o conversor não a descarta nem a corrige.
- **Mês do arquivo corrente.** O arquivo corrente não traz mês de referência; o lake usa o mês da data de coleta. Não conferi que o conteúdo corresponda a esse mês. Quando o mês fechado sai no histórico, prefira o histórico.
- **Cobertura.** O bruto tem o histórico de 2023-04 a 2026-06 sem lacuna (39 meses, conferido em 2026-12-14); a página do portal listava ZIPs até agosto de 2026 em 2026-11-09, e os de 2026-07 e 2026-08 não constavam do bruto nessa data.
- **Dado pessoal.** Os arquivos trazem nome e remuneração por servidor, publicados pelo próprio portal; o CPF vem parcialmente mascarado. Use conforme a legislação de proteção de dados.
- Conferências feitas em 2026-11-09 (com o fetcher 0.2.2, sobre amostras de 2012-06, 2023-04, 2025-06, 2025-07 e dos primeiros 60 MB do arquivo corrente de 2026-10-24) e em 2026-12-14 (cabeçalhos de todos os arquivos vigentes do bruto, linhas e CRC dos ZIPs de 2025-07, 2026-05 e 2026-06 e conversão de arquivos reais de 2012-10, 2019-10 e 2025-07 com o conversor novo, sem diferença de valor além dos nomes e dos espaços).

## Exemplos

Remuneração líquida média e quantidade de linhas por grupo em abril de 2023, sobre a série do histórico:

```python
import polars as pl

rem = pl.scan_parquet("lake/transparencia-sp/remuneracao/**/*.parquet", hive_partitioning=True)
por_grupo = (
    rem.filter((pl.col("ano") == 2023) & (pl.col("mes") == 4))
    .unique()  # descarta linhas inteiramente repetidas
    .group_by("grupo")
    .agg(
        pl.len().alias("linhas"),
        pl.col("total_liquido_r").mean().alias("liquido_medio"),
    )
    .sort("linhas", descending=True)
    .collect()
)
```

## Referências

- Página de remuneração do portal: https://www.transparencia.sp.gov.br/Remuneracao
- Dicionário de dados do portal: https://www.transparencia.sp.gov.br/Dicionarios/Dicionario%20de%20dados%20-%20Remuneracao.xlsx
- Licença Creative Commons 4.0 (CC BY 4.0), linkada no rodapé do portal: https://creativecommons.org/licenses/by/4.0/deed.pt-br
