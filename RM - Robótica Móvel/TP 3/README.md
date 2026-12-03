# Trabalho Prático 3: Exploração e Mapeamento

DCC042, Robótica Móvel, UFMG, segundo semestre de 2026.

**Dupla:**

- Vinicius Trindade Dias Abel, matrícula 2020007112.
- Gustavo Ferreira Dias, matrícula 2017068270.

## Arquivos entregues

- `executar.py`: inicia o teste, controla o robô e salva os resultados.
- `simulador.py`: lê a pose e o laser e comanda as rodas pelo CoppeliaSim.
- `navegacao.py`: calcula as velocidades de navegação.
- `mapeamento.py`: atualiza o mapa de ocupação.
- `comparar_resolucoes.py`: calcula três mapas a partir das mesmas leituras do laser.
- `verificar_resultados.py`: confere os arquivos e as condições dos sete testes.
- `requirements.txt`: dependências dos programas Python.
- `cenas/`: cenas estática e dinâmica do CoppeliaSim.
- `TP3_Relatorio.pdf`: documentação com a implementação, os testes e a análise.

## Preparação

Abra um terminal na pasta extraída do ZIP e instale as dependências:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

Abra o CoppeliaSim Edu 4.10 e carregue a cena indicada em cada etapa. Antes de cada teste, deixe a simulação parada, ajuste a posição e a orientação do Kobuki e execute o comando correspondente no terminal. O programa inicia e encerra a simulação. A duração dos comandos corresponde ao tempo dentro do simulador. A execução no computador pode levar mais tempo.

## Testes de resolução na cena estática

Carregue `cenas/cena-tp3-estatico.ttt`. Posicione o Kobuki em **(-4, -4) m**, com orientação **0 rad**. Recarregue a cena e repita o posicionamento antes de cada comando:

```bash
python3 executar.py --experimento resolucao_001 --duracao 300
python3 executar.py --experimento resolucao_010 --duracao 300
python3 executar.py --experimento resolucao_050 --duracao 300
```

Os comandos avaliam células de 0,01 m, 0,10 m e 0,50 m. Após os três testes, execute a comparação com as mesmas leituras de laser do teste de 0,10 m:

```bash
python3 comparar_resolucoes.py
```

## Testes nas duas cenas

Para cada comando, carregue a cena indicada na tabela e ajuste a pose inicial. Recarregue a cena entre os testes.

| Teste | Cena | Posição inicial (m) | Orientação inicial (rad) | Duração simulada (s) |
| --- | --- | ---: | ---: | ---: |
| Estático A | `cena-tp3-estatico.ttt` | (-4, -4) | 0 | 360 |
| Estático B | `cena-tp3-estatico.ttt` | (4, 4) | -3,14 | 360 |
| Dinâmico A | `cena-tp3-dinamico.ttt` | (-4, -4) | 0 | 360 |
| Dinâmico B | `cena-tp3-dinamico.ttt` | (4, 4) | -3,14 | 360 |

```bash
python3 executar.py --experimento estatico_a --celula 0.1 --duracao 360
python3 executar.py --experimento estatico_b --celula 0.1 --duracao 360
python3 executar.py --experimento dinamico_a --celula 0.1 --duracao 360
python3 executar.py --experimento dinamico_b --celula 0.1 --duracao 360
```

## Arquivos produzidos e conferência

Cada teste cria uma pasta em `resultados/` com o mapa final (`occupancy_grid.png`), a rota e as leituras do laser (`rota_laser.png`), capturas incrementais (`incremental_*.png`), os dados numéricos (`dados.npz`) e um resumo (`resumo.json`). A opção `--sem-janela` grava os arquivos sem abrir o gráfico ao vivo.

Depois dos sete testes e da comparação das resoluções, confira os arquivos:

```bash
python3 verificar_resultados.py
```

Se repetir um teste, recarregue a cena, ajuste a pose inicial e acrescente `--sobrescrever` ao comando. Essa opção substitui os arquivos de saída conhecidos daquele teste.
