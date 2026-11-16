# Análise integrada de experimento

O script `experiment_analyzer.sh` analisa os PCAPNGs do `webserver` e os CSVs
de métricas dos node actors cujo nome começa com `client`. Ele executa:

- médias de tempo de resposta e contagem de erros antes, durante e depois do
  intervalo de ataque;
- vazão capturada em Mbps por segundo;
- gráfico combinado da vazão e da distribuição temporal dos erros dos clientes.

Todos os comandos abaixo executam dentro do Podman; Python e as demais
dependências não precisam estar instaladas no host.

## Experimento 390

Defina os caminhos absolutos do checkout deste repositório e do arquivo do
experimento. Para o experimento 390 do laboratório:

```bash
ANALYSIS_REPO=/caminho/para/dataset-mentored-iot
EXP_FILE=/caminho/para/experiment_390.tar.gz
```

Execute o analisador usando duração de 180 segundos e ataque entre T+60s e
T+120s:

```bash
podman run --rm \
    -v "$ANALYSIS_REPO:/app" \
    -v "$EXP_FILE:/data/experiment_390.tar.gz:ro" \
    ghcr.io/khalilsantana/dataset-mentored-iot-2024 \
    /app/scripts/server-analysis/experiment_analyzer.sh \
    /data/experiment_390.tar.gz 180 60 120
```

A captura e os dados dos clientes deste experimento cobrem aproximadamente
147s e 139s desde o início, respectivamente. A duração de 180s mantém toda a
amostra disponível na janela analisada; o restante do gráfico ficará sem
dados. O PNG é salvo em `scripts/server-analysis/output_1s_<data-hora>.png`.

## Outros experimentos

O script recebe quatro argumentos posicionais:

```text
experiment_analyzer.sh <arquivo.tar.gz> <duração-segundos> <início-ataque-segundos> <fim-ataque-segundos>
```

Exemplo para um experimento diferente, com ataque de T+30s a T+90s:

```bash
podman run --rm \
    -v "$ANALYSIS_REPO:/app" \
    -v "$EXP_FILE:/data/experiment.tar.gz:ro" \
    ghcr.io/khalilsantana/dataset-mentored-iot-2024 \
    /app/scripts/server-analysis/experiment_analyzer.sh \
    /data/experiment.tar.gz 180 30 90
```

## Como os valores são calculados

- Cada pacote contribui com o comprimento total do quadro capturado (`frame
  length`) para a soma do respectivo segundo. A vazão exibida é essa soma em
  bytes/s multiplicada por 8 e dividida por 1.000.000. Como a captura inclui
  tráfego nos dois sentidos, a série é agregada e não separa entrada de saída.
- O resumo dos clientes combina as amostras de todos os arquivos
  `results/client_metrics.csv` dos atores `client*`. Erros são respostas cujo
  campo `delay (seconds)` não é numérico; as médias usam apenas as respostas
  numéricas válidas. As faixas são `[0, ataque)`, `[ataque, fim)` e `[fim,
  duração)`.
- O gráfico usa o timestamp Unix do pacote para alinhar a captura ao início
  do experimento, evitando dependência do fuso horário do host ou do
  contêiner. Os dados anteriores ao marcador de início são descartados.