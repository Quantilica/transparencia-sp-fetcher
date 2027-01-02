# Changelog

Todas as alterações notáveis neste projeto serão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/),
e este projeto adere ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [0.5.4] - 2027-01-02

### Corrigido

- **Meses repetidos no lake.** De 2023-04 a 2024-06 a fonte publica o mês na série RAR e no ZIP do histórico, e a conversão gravava os dois; agora vale o histórico, e o RAR só entra se o histórico do mês faltar ou falhar. Nos ZIPs que trazem o consolidado e um arquivo por grupo (2026-05, 2026-06 e 2026-10), vale o consolidado quando a soma das linhas dos grupos é a dele. As saídas repetidas que já estavam no lake são apagadas na conversão, com um aviso para cada uma.
- **Conteúdo de outro mês.** O RAR de 2018-03 republicado em 2024-09-03 traz a folha de 2017-03. Um contêiner cujo conteúdo é anterior ao mês do nome não é mais gravado: a conversão avisa e usa a versão anterior do arquivo, se houver no bruto. A saída errada que já estava no lake é apagada.

### Alterado

- A revisão do conversor de `remuneracao` sobe para 3: a próxima conversão refaz o dataset inteiro, sem `--force`.

## [0.5.3] - 2027-01-01

### Alterado

- A base do catálogo passa a vir do `quantilica-core`; ids, URLs, nomes de arquivo e o plano do `check` não mudam.

## [0.5.2] - 2027-01-01

### Removido

- Auxiliares de catálogo sem chamador no módulo interno `_catalog_base` (`annual_datasets` e `monthly_datasets`). O catálogo não muda.

### Corrigido

- No Windows, a CLI autônoma volta a expandir `~`, variáveis de ambiente e curingas nos argumentos. O piso sobe para `quantilica-core>=0.45.0`.

## [0.5.1] - 2026-12-29

### Alterado

- **O que era cópia local passa a vir do `quantilica-core` e do `quantilica-analytics`.** `cli.py` usa `load_host_app`/`standalone_main`; o `convert` do plugin vem de `lazy_lake_convert`; `contrato()` e a mensagem de erro em uma linha usam `load_packaged_contract` e `one_line` do `quantilica-analytics`; os quatro testes de molde (identidade, CLI autônoma, `convert` sem o extra e documentação) viram uma classe de `quantilica.core.testing`. Nenhum comportamento muda; a CLI autônoma deixa de alterar `sys.argv`. Os pisos sobem para `quantilica-core>=0.40.0` e `quantilica-analytics>=0.25.0`.

## [0.5.0] - 2026-12-22

### Adicionado

- **Regra de renomeação do bruto** (`transparencia_sp_fetcher.renomeacoes:renomear`, entry point `quantilica.renomeacoes`): mapeia `corrente/`, `historico/`, `rar/`, `derivados/` e `dicionario/` para `remuneracao-corrente/`, `remuneracao-historico/`, `remuneracao-rar/`, `remuneracao-derivados/` e `_documentacao/`, preservando carimbos `@AAAAMMDD` e extensões, com idempotência e recusa (`ValueError`) de caminhos inesperados.
- **Contrato de colunas do dataset `remuneracao`** (`src/transparencia_sp_fetcher/contratos/remuneracao.columns.toml`, empacotado com o fetcher e lido por `transparencia_sp_fetcher.lake.contrato()`): nome no lake, cabeçalhos de todas as eras na fonte, tipo, formato, descrição e unidade de cada uma das 21 colunas. A tabela Variáveis e o esquema de `docs/datasets/` derivam dele.

### Alterado

- **BREAKING (nomes de grupos e pastas do bruto):** os grupos canônicos passam a ser `remuneracao-corrente`, `remuneracao-historico`, `remuneracao-rar` e `_documentacao` (os nomes antigos `corrente`, `historico`, `rar` e `dicionario` seguem como aliases em `GROUP_ALIASES`). Os `base_id` e ids das entradas passam a usar kebab-case igual à pasta (`remuneracao-corrente`, `remuneracao-historico_<AAAA-MM>`, `remuneracao-rar_<AAAA-MM>`). O conversor lê os dois layouts durante a transição e deduplica arquivos legados cujo equivalente já existe no caminho novo; declara `PARTES` para ligação bruto-lake e trata `_documentacao/` como auxiliar.
- `storage`: o token de partição trimestral deixa de usar zero à esquerda (`AAAA-T1` em vez de `AAAA-T01`), alinhando `DataRepository.path_for_entry` à convenção de nomes do projeto (nenhum arquivo coletado usava partição trimestral).

- **BREAKING (para quem lê o lake): o Parquet passa a ser tipado e os nomes de 18 das 21 colunas mudam** (`contract_version` 2, `quantilica.schema_version` 2). Os valores em reais saem de `float64` para `decimal(18,2)` exato e `data_de_ingresso` e `data_de_nomeacao_no_cargo` saem de texto para `date`. Nomes: `nome` → `nome_servidor`, `cargo` → `nome_cargo`, `orgao` → `nome_orgao`, `grupo` → `grupo_funcional`, `regime_de_contratacao` → `regime_contratacao`, `jornada_de_trabalho` → `jornada_trabalho`, `referencia` → `referencia_salarial`, `data_de_ingresso` → `data_ingresso`, `data_de_nomeacao_no_cargo` → `data_nomeacao_cargo`, `remuneracao_do_mes` → `valor_remuneracao_mes`, `remuneracao_do_mes_com_abono_e_redutor` → `valor_remuneracao_mes_com_abono_e_redutor`, `ferias_e_13o_salario` → `valor_ferias_13o_salario`, `pagamentos_eventuais` → `valor_pagamentos_eventuais`, `licenca_premio_indenizada` → `valor_licenca_premio_indenizada`, `abono_permanencia_outras_indenizacoes` → `valor_abono_permanencia_outras_indenizacoes`, `redutor_salarial` → `valor_redutor_salarial`, `total_bruto` → `valor_total_bruto`, `total_liquido_r` → `valor_total_liquido`. `cpf`, `situacao_funcional` e `grau` não mudam de nome (o `cpf` segue mascarado, como a fonte publica). Um lake gerado por versões anteriores precisa ser reconstruído (`convert --force` não basta: misturaria colunas antigas e novas); a revisão do conversor sobe para 2.
- Os cabeçalhos de todas as eras entram no contrato, em uma coluna por conceito; saem do conversor o esquema `ESQUEMA`, as eras `ERAS` e o `EraSchemaResolver`. Os dois totais da série antiga continuam em colunas separadas da remuneração do mês, pois não são o mesmo conceito.
- Uma coluna do arquivo que o contrato não declara faz a conversão do arquivo falhar, com o nome da coluna na mensagem; antes ela era gravada como texto.
- Um valor que não converte para o tipo da coluna vira nulo até 0,1% das linhas do arquivo (contado em `quantilica.cast_nulls` e no aviso da conversão); acima disso o arquivo falha, com coluna, contagem e exemplos. Em todo o bruto (191 arquivos, 201,66 milhões de linhas) só há uma data inválida da fonte (`51/60/ 202` em `data_ingresso`, 5 linhas de 2026-04 e 2026-05), que vira nulo.
- A tipagem passa a ser feita pelo DuckDB, depois do aparo do texto pelo Polars (o motor Polars do contrato levava cerca de 90 s por arquivo de 1 milhão de linhas, contra cerca de 10 s).
- A mensagem de erro de conversão de um arquivo passa a ter todas as linhas do erro do motor (antes, só a primeira), para que a coluna que falhou apareça.
- O extra `analysis` passa a depender de um `quantilica-analytics` (e de um `quantilica-core`) com contrato de colunas tipado (`DataContract.from_toml`, `SCHEMA_VERSION`); os pisos de versão são fixados na release.

## [0.4.0] - 2026-12-15

### Corrigido

- Os aliases de grupo passam ao SDK como `alias -> [grupo]`, o formato que ele espera.
- `lake`: o ZIP que traz o mesmo arquivo em `.csv` e `.txt` (`Remuneracao.csv` e `Remuneracao.txt`, de 2025-07 em diante) lê só o `.csv`. Os dois davam a mesma chave de saída, e o `.txt` era contado como "em dia" sem ser lido (inflava `skipped`); um `.txt` diferente do `.csv`, como o `RemuneracaoAtivos.txt` de 2026-05 (cabeçalho de onze colunas sobre linhas de dezoito), nunca valeu, mas passava em silêncio. Agora o membro repetido não é lido e, se o CRC do ZIP mostra que o conteúdo difere, a conversão avisa (`ConvertResult.warnings`).
- `lake`: o texto sai sem espaços nas pontas (`nome` vinha com o preenchimento à direita do portal em 908.152 das 1.036.618 linhas de 2025-07), e texto só com espaços vira nulo.
- `lake`: um valor em reais que não converte para número continua virando nulo, mas agora com a contagem exata por coluna em `ConvertResult.warnings` e num único aviso de log por arquivo (antes passava em silêncio; o resolver avisaria uma vez por lote, centenas de linhas por arquivo, e o aviso por lote fica calado). A contagem usa um resolver por lote: os lotes rodam em paralelo e um resolver compartilhado zerava o `cast_failures` de um lote com o de outro.

### Alterado

- **Mudança de contrato:** o dataset `remuneracao` passa a ter as mesmas 21 colunas, na mesma ordem e com o mesmo tipo, em todo arquivo, em vez de 32 colunas que mudavam de nome a cada era do cabeçalho (o esquema canônico, `ESQUEMA`, e as eras, `ERAS`, ficam em `transparencia_sp_fetcher.lake`; a harmonização usa o `EraSchemaResolver` do `quantilica-analytics`). Colunas renomeadas para o nome da era mais longa: `tot_remun` e `remuneracao` viram `remuneracao_do_mes`; `totdomes` e `totmes_final` viram a coluna nova `remuneracao_do_mes_com_abono_e_redutor` (não são a mesma coisa: por pessoa, `TOTMES_FINAL` de 2016-05 é `TOT_REMUN` + `TOT_AB_PERM` + `TOT_REDUTOR` de 2016-06, igual em 94,5% das 14.828 pessoas com redutor, e `remuneracao_do_mes` fica nula antes de 2016-06); `tot_feria13` e `ferias_13o`, `ferias_e_13o_salario`; `tot_pgeven`, `pagamentos_eventuais`; `tot_lic_pre` e `licenca_premio`, `licenca_premio_indenizada`; `tot_ab_perm` e `abono_permanencia`, `abono_permanencia_outras_indenizacoes`; `tot_redutor` e `redutor`, `redutor_salarial`; `totbruto` e `totbru_final`, `total_bruto`; `totliq`, `totliq_final` e `rendimento_liquido`, `total_liquido_r`; `situacao` (2019-06 a 2021-02, que traz o grupo), `grupo`; `situacao_de_desligamento`, `situacao_funcional`; `jornada`, `jornada_de_trabalho`; `ingresso`, `data_de_ingresso`; `nomeacao`, `data_de_nomeacao_no_cargo`. A coluna que a era não publica (por exemplo `cpf` fora do arquivo corrente e dos ZIPs de 2026-06 em diante, ou `total_bruto` depois de 2016-05) agora existe e vem nula, com o tipo do esquema. Os valores não mudam, só os nomes, a ordem das colunas e os espaços das pontas do texto; uma coluna que nenhuma era conhece segue no fim com o nome normalizado. Consumidores que liam as colunas pelo nome de cada era precisam trocar para os nomes canônicos (tabela em `docs/datasets/remuneracao.md`). O próximo release é minor.
- O build reconverte sozinho, sem `--force`, todas as partições antigas de `remuneracao`: o conversor passa a declarar uma revisão por dataset (`REVISAO_DO_CONVERSOR`, hoje `{"remuneracao": 1}`), gravada no rodapé de cada Parquet, e o `LakeWriter` usa `if_converter_older=True`. A reconversão reabre cerca de 190 arquivos de mais de 1 milhão de linhas e regrava as mesmas chaves de saída (nenhum Parquet antigo fica órfão).
- Pisos: `quantilica-analytics>=0.18.0` (a revisão do conversor usa `converter_revision` e `if_converter_older` do `LakeWriter`) e `polars>=1.30.0` (o analytics 0.18 não grava Parquet com o polars 1.0) no extra `analysis`; `typer>=0.15.4` no grupo `dev` (o `typer` 0.15.0 não funciona com o `click` atual no teste do plugin).
- `docs`: página e esquema de `remuneracao` descrevem as 21 colunas, a equivalência entre os cabeçalhos de cada era e os cuidados novos (o ZIP de 2026-05 traz cada linha em dobro; 2023-04 a 2024-06 e 2026-05/06 têm o mesmo mês em mais de um Parquet do lake, que a conversão ainda grava).
- Piso de `quantilica-core` sobe para 0.28.2 (dependência base e extra `docs`): o `select_current` passa a preservar o tipo `Path`, e o pyright bloqueante do CI depende disso.
- O CI passa a rodar o pyright como verificação bloqueante.

## [0.3.1] - 2026-12-01

### Corrigido

- A sondagem de frescor do `check` deixa de enviar `Range` (`probe_use_range=False`): na fonte, o `Last-Modified` de uma resposta parcial difere do da resposta completa, o que gerava datas divergentes entre o plano e o download. Com `quantilica-cli` anterior à 0.31.0 o parâmetro é omitido e nada muda.

## [0.3.1] - 2026-12-01

### Corrigido

- A sondagem de frescor do `check` deixa de enviar `Range` (`probe_use_range=False`): na fonte, o `Last-Modified` de uma resposta parcial difere do da resposta completa, o que gerava datas divergentes entre o plano e o download. Com `quantilica-cli` anterior à 0.31.0 o parâmetro é omitido e nada muda.

## [0.3.0] - 2026-11-28

### Corrigido

- Coleta do histórico: os meses de março (2024, 2025 e 2026) nunca eram coletados, sem nenhum aviso e com o `sync` saindo 0: a página escreve o mês com entidade HTML (`mar&#xE7;o`), o parser antigo não a decodificava e descartava a linha. O parser novo decodifica entidades. A URL de download de cada mês passa a ser o `href` da linha como a página o publica (`/Remuneracao/downloadhistorico?id=N&f=zip`), resolvido contra a URL da página, em vez de reconstruída a partir do id; o id continua sendo extraído do `href`, e um `href` sem `f=` é usado como veio. O nome do mês é lido com as entidades HTML decodificadas (`Mar&ccedil;o` é Março) e a sondagem lê só cabeçalhos (abaixo). Meses antigos que nunca tinham sido coletados (março de 2024, 2025 e 2026, que existem na fonte) passam a ser baixados.
- Descoberta do histórico: o mês deixa de receber o id de outro. A página era lida por uma expressão regular que atravessava linhas da tabela; um mês sem link de download herdava o id da linha seguinte (setembro ficava com o arquivo de outubro, e outubro sumia). O parser agora lê a tabela linha a linha (`html.parser`): cada linha tem o seu mês e, se houver, o seu id; mês sem link fica fora do catálogo, registrado em `warning`.
- Descoberta do histórico: falha na sondagem de um mês não o tira mais do catálogo em silêncio. Só `404` (listado e ainda não publicado) e `405` que persiste na sondagem (indisponível agora) deixam o mês de fora, com `warning`; nenhum dos dois conta como erro de download. Exceção, `403`, `429`, `5xx` ou HTML no lugar do arquivo fazem o mês entrar no catálogo assim mesmo; o download decide e conta o erro, e o `sync` sai com 3 (ou 1 se nada baixou). Depois de 5 falhas seguidas a sondagem para e os meses restantes entram sem sondar, em vez de esperar o retry de dezenas de meses. A sondagem lê só cabeçalhos (`Range: bytes=0-0`, e o HEAD recusado com 405 cai num GET com `Range` cujo corpo não é lido; aceita 200 e 206), com tempo limite de 20 s e 2 tentativas próprios (o download mantém os do host): o pior caso até a parada fica em cerca de 3,5 minutos.
- Descoberta do histórico: página ilegível (`403`, `5xx`, rede), sem nenhuma linha `AAAA - Mês`, com linhas mas nenhum link de download, ou com todos os meses em `404`, levanta `DiscoveryError` (o `sync` sai 1) em vez de devolver catálogo vazio com saída 0. A falha não fica em cache no processo. Atenção: o catálogo é montado antes do download, então a falha derruba a execução inteira; `sync corrente dicionario` segue possível.
- A sondagem usa o cliente padrão do host quando ele está instalado (respeita `QUANTILICA_HTTP_*`, `QUANTILICA_SSL_VERIFY` e o bundle de CA) e, sem o host, um cliente do core com a verificação TLS lida do ambiente. Antes era um `HttpClient()` sem nada disso.

### Alterado

- A sondagem dos meses listados segue um ritmo por host (uma requisição a cada 0,5 s, uma por vez, com pausa do host inteiro num `429`), para não parecer varredura ao firewall da fonte. O número de sondagens não muda (uma por mês com link); a descoberta passa a levar 0,5 s a mais por mês sondado.
- Testes: `list_historico` ganha cobertura com transporte simulado (parser com mês sem link, `<tr>` sem fechamento, recorte realista da página, 404, 403, 429, 500, exceção de rede, HTML no lugar do arquivo, parada após falhas seguidas, página ilegível ou sem linhas, todos os meses em 404 ou 405, `href` usado como publicado, sondagem por `Range` sem ler o corpo, 405 persistente, entidade no nome do mês).

### Removido

- `TransparenciaSpClient.download_corrente`, `download_historico` e `download_dicionario`: chamavam `download_with_manifest` sem `source_id`, `dataset_id` e `producer` (e com `manifest_path=`, que não existe), isto é, `TypeError` certo na chamada real; os testes mockavam o método. Nada as usava: o download é do `sync` do host.

### Adicionado

- `lake`: o conversor passa a expor `inventory(input_dir)`, que diz à auditoria de cobertura o que cada bruto é. Os contêineres e CSVs mensais vigentes (`rar`, `historico`, `corrente`) seguem esperando Parquet; o dicionário de dados (XLSX) e o que o conversor não abre são `nao_tabular`; versão anterior de um bruto é `superado`; e os 145 Parquets de `derivados/remuneracao_AAAA-MM@...` (acervo da coleta antiga, de 2012-06 a 2024-06) são `gemeo` do contêiner do mesmo mês, que é o que o conversor lê (a contagem de linhas bate em 144 dos 145 meses; em 2018-03 o derivado vem de outra versão do contêiner, 1.085.144 linhas contra 1.078.798 do vigente, e como o lake vale só pela versão vigente ele não entra: fica no bruto como acervo). Um derivado cujo mês não tem contêiner vigente no bruto continua esperando Parquet, e a auditoria o acusa: o inventário nunca esconde um mês que só existe como derivado. Antes, a auditoria local reprovava a fonte com 146 `sem_parquet` (145 derivados e o dicionário).

## [0.2.6] - 2026-11-19

### Adicionado

- Testes: identidade do registro conferida.

### Alterado

- Piso de `quantilica-analytics` do extra `analysis` sobe para 0.15.0 (`origin_outputs`, `LakeWriter.origin_complete`).
- CI e infraestrutura alinhados ao template (fetcher-template v0.2.1).

### Corrigido

- `lake`: o build sem mudança não lê mais o bruto. Antes de qualquer acesso ao arquivo (assinatura, diretório central do ZIP, listagem do RAR), o conversor confere `origin_complete`: cada Parquet declara a lista de todas as saídas do arquivo (`origin_outputs`, os membros, listados antes da primeira gravação) e o arquivo só é pulado, sem ser aberto, quando todas existem com o sha256 atual (do sidecar, sem ler o arquivo). Uma conversão interrompida ou um membro que falha deixa a declaração incompleta e o arquivo é reaberto e o erro contado a cada build, como antes. Membro só com cabeçalho (que não gera Parquet) é conferido antes da primeira gravação, só quando é pequeno, e fica fora da lista; um membro grande sem dado só custa reabrir o arquivo. Lake gravado sem a declaração reconverte uma vez e depois pula. Os sidecars `.manifest.json` deixam de ser abertos. As contagens de `converted`/`skipped`, `force` e o bruto novo ou alterado seguem como antes.
- CI: o pyproject declara o PyPI antes do índice Quantilica (`[[tool.uv.index]]`), e o workflow perde `--index` e `--index-strategy`. Com a estratégia padrão `first-index`, o `uv sync` só consulta o índice para o que não está no PyPI (`quantilica-analytics`) e deixa de receber o 503 intermitente que o GitHub Pages devolve a caminhos inexistentes.

## [0.2.5] - 2026-11-14

### Corrigido
- Série antiga (RAR) do `remuneracao` volta a ser lida onde não há `libarchive` (como no Windows): sem ela, a conversão recorre ao executável do 7-Zip (`7z`/`7z.exe` no PATH, `%ProgramFiles%\7-Zip\7z.exe` ou o caminho de `QUANTILICA_7Z`), listando os membros com `7z l -slt -ba` e lendo cada um em streaming com `7z e -so`. A `libarchive` continua sendo a primeira opção. Código de saída diferente de zero vira erro com o stderr do 7z; o 7z sem codec RAR (o do Fedora) e a falta de ambos dão `RarUnavailableError` citando as duas saídas. <!-- hygiene-ok -->

## [0.2.4] - 2026-11-14

### Corrigido
- `remuneracao`: CSV sem linha de cabeçalho (`remuneracao_2026-05`, o portal publicou os membros sem ela) não vira mais colunas com nome de dado (`a_ucena_rosa...`, `1_400_00`, `''`, `duplicated_N`). Sem cabeçalho (a primeira linha traz valores monetários ou datas), a linha é registro e as 18 colunas ganham os nomes atuais (`nome`, `cargo`, ..., `data_de_nomeacao_no_cargo`); com outra largura o membro dá erro. Arquivos com cabeçalho não mudam.

### Adicionado
- O fetcher declara os fatos da fonte (`FetcherInfo`: id canônico, apelidos, órgão, licença, página e cadência) para o registro de fetchers da Quantilica.

### Alterado
- Requer `quantilica-core>=0.19.0` (e `quantilica-cli>=0.17.0` como host).
- `FetcherInfo.licenca` passa a declarar a licença da fonte: Sem licença declarada; dados públicos pela Lei 12.527/2011 (LAI) e Decreto 8.777/2016.

## [0.2.3] - 2026-11-09

### Adicionado
- Documentação dos dados em `docs/`: página da fonte, página do dataset `remuneracao` com dicionário de todas as variáveis (por era) e esquema de referência do lake, verificados por `tests/test_docs.py`.

## [0.2.2] - 2026-11-06

### Corrigido
- A sondagem dos arquivos históricos registra em `warning` o mês e o motivo quando um arquivo está indisponível, em vez de descartá-lo sem rastro.
- CI: instala a biblioteca `libarchive` do sistema e sincroniza com o extra `rar`, para que os testes de leitura de RAR deixem de ser pulados.

## [0.2.1] - 2026-11-04

### Corrigido
- `lake`: `dicionario_remuneracao@*.xlsx` (e `leia-me`) é arquivo auxiliar, não série mensal: deixa de ser erro de período e não vira partição `ano/mes` (conta como ignorado).
- `lake`: linha com mais campos que o cabeçalho (`RemuneracaoAtivos.txt`) não derruba mais o membro: os campos excedentes são unidos, com `;`, à última coluna, sem perder nem truncar linhas, com aviso no log.

## [0.2.0] - 2026-11-04

### Adicionado
- Série antiga em RAR (jun/2012–mar/2023, 130 meses) como grupo `rar` (aliases
  `serie_antiga`, `historico_rar`): `rar_url` monta o nome com o mês por extenso
  (`Março` até 2016, `Marco` de 2017 em diante). O lake lê o RAR em streaming por
  membro via `libarchive-c` (extra `rar`), com erro claro (`RarUnavailableError`) se a
  libarchive faltar. Substitui a constante morta `DOWNLOAD_RAR_URL`.

### Corrigido
- Lake: cada membro (ZIP, RAR ou CSV solto) é um arquivo de origem próprio, com chave
  composta `arquivo__membro`; antes só o primeiro membro chegava ao lake. Leitura em
  streaming com decodificação estrita (`latin-1` no RAR; `utf-8-sig` e depois `cp1252`
  no resto), sem `errors="replace"`: byte inválido vira erro contado.
- Lake: fim do default silencioso `2024-01`. O período vem do nome; só o arquivo
  corrente (sem mês de referência no conteúdo) usa o mês do carimbo `@AAAAMMDD`. Sem
  nenhum dos dois, o arquivo não é convertido e o erro é contado. Colunas monetárias
  das eras antigas (`TOTMES_FINAL`, `TOTBRUTO`, `TOTLIQ`...) também são numéricas.
- Política de frescor volta a F2 (`HEAD_FALLBACK_GET`): `REMOTE_ONLY` (F3, para fontes sem validadores) causava re-download diário de fontes com Last-Modified/ETag, porque descartava o Last-Modified e o nome do arquivo caía em `@hoje`.
- A série histórica usa os `id` numéricos publicados na página
  (`downloadhistorico?id=71&f=zip`), não `ano`/`mes` (404 em todos os meses).
- A descoberta sonda os cabeçalhos e ignora meses ainda não publicados (404)
  ou bloqueados (405), evitando alerta diário falso.
- Sem o extra `analysis`, o comando `convert` termina com código 1 e a instrução de instalação (`quantilica install transparencia-sp --extra analysis`), sem traceback.

## [0.1.0] - 2026-11-01

### Adicionado
- Versão inicial do pacote `transparencia-sp-fetcher` (`quantilica transparencia-sp`).
- Suporte a `list`, `check`, `sync` e verificação de frescor via SDK `FetcherApp`.

- Conversor Universal Hive Parquet Lake com `DatasetSpec` em `lake.py`.

