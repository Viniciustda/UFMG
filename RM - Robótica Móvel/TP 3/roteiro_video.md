# Roteiro de narração do TP 3

O vídeo `video_tp3_sem_narracao.mp4` dura 6:48. Cada intervalo corresponde às imagens da montagem. Grave a voz em ritmo natural, com uma pausa curta no fim de cada bloco. Os valores vêm dos arquivos da pasta `resultados/`.

## 0:00 a 0:20 | Apresentação

Este é o Trabalho Prático três de Robótica Móvel. Vinicius Trindade Dias Abel e Gustavo Ferreira Dias programaram a exploração de duas cenas no CoppeliaSim com um robô Kobuki. O objetivo é construir um mapa global de ocupação a partir da pose do robô e das leituras do laser.

## 0:20 a 0:40 | Simulação real

Esta gravação mostra o CoppeliaSim durante o teste Dinâmico A. O Kobuki se desloca pela cena, o laser desenha os raios vermelhos e uma pessoa atravessa a sala. O programa registra as medições durante a execução e atualiza o mapa a cada varredura.

## 0:40 a 1:08 | Cenas e objetivo

A cena estática contém paredes e obstáculos fixos. A cena dinâmica acrescenta objetos móveis. Na grade, tons claros indicam espaço livre, tons escuros indicam ocupação e o cinza indica ausência de observação. Os testes mostram como poses iniciais diferentes e o movimento dos objetos alteram a rota e o mapa.

## 1:08 a 1:40 | Método

A RemoteAPI fornece a pose do Kobuki. O programa transforma a origem e os pontos do laser para o referencial global. O algoritmo de Bresenham identifica as células atravessadas por cada raio. O percurso recebe evidência livre, e a célula do retorno recebe evidência ocupada. A grade acumula essas evidências em log odds e limita seus valores para permitir correções posteriores. O programa acrescenta um ruído pequeno às distâncias e aos ângulos antes da atualização do mapa.

## 1:40 a 2:08 | Navegação

O controle examina os setores frontais e laterais do laser. O Kobuki acompanha paredes à direita e desvia de obstáculos à frente. A linha laranja mostra a rota. Os pontos azuis mostram retornos do laser no referencial global. O controle recebe as leituras originais, enquanto o mapa recebe as leituras com ruído artificial.

## 2:08 a 2:56 | Evolução incremental do Estático A

Estas imagens mostram o mapa do Estático A em intervalos de cerca de 30 segundos simulados. O robô partiu de menos quatro metros nos eixos x e y. As primeiras leituras revelaram a faixa inferior. Depois, a rota avançou pelo lado direito e registrou paredes e obstáculos internos. Ao fim de 360 segundos, o teste observou 87,13 metros quadrados de células da grade. Parte da sala superior permaneceu desconhecida neste ensaio. O teste Estático B alcançou essa região a partir de outra pose.

## 2:56 a 3:31 | Comparação controlada das resoluções

Os três primeiros testes adotaram células de 0,01, 0,10 e 0,50 metro. As trajetórias divergiram apesar da mesma posição inicial e da mesma semente. Por isso, esta figura recalcula as três grades com as mesmas 1.501 varreduras de uma única trajetória. A célula fina mostra contornos detalhados, mas deixa traços esparsos entre raios. A célula grossa agrupa obstáculos próximos. A célula intermediária preserva a separação das estruturas.

## 3:31 a 3:59 | Escolha da célula

A grade inicial de 0,01 metro contém quatro milhões de células. A de 0,10 metro contém 40 mil, e a de 0,50 metro contém 1.600. Com as mesmas varreduras, os tempos acumulados de atualização foram 6,04, 3,17 e 2,98 segundos, respectivamente. A dupla escolheu 0,10 metro pela leitura dos obstáculos e pelo custo menor que o da grade fina.

## 3:59 a 4:31 | Dois testes estáticos

Os dois testes estáticos duraram 360 segundos. O teste A partiu de menos quatro, menos quatro metros e observou 87,13 metros quadrados. O teste B partiu de quatro, quatro metros, com orientação próxima de menos 3,14 radianos, e observou 96,59 metros quadrados. O teste B acrescentou 12,87 metros quadrados que A não havia observado. A união chegou a 100,00 metros quadrados de células da grade. Posição e orientação mudaram juntas, então a comparação não isola o efeito de cada uma.

## 4:31 a 5:03 | Dois testes dinâmicos

Na cena dinâmica, o teste A observou 70,15 metros quadrados de células. O teste B partiu de quatro, quatro metros, atravessou as salas superiores e observou 95,65 metros quadrados. Ele acrescentou 28,90 metros quadrados ao conjunto do teste A. A união chegou a 99,05 metros quadrados. Esses números contam células observadas pelos raios, sem indicar uma porcentagem de cobertura física da cena. Objetos móveis deixaram marcas em posições sucessivas no mapa.

## 5:03 a 5:51 | Evolução incremental do Dinâmico A

A sequência mostra o mapa Dinâmico A durante 360 segundos simulados. No começo, o robô revelou a faixa inferior. Depois, alcançou o lado direito e a sala superior direita. O mapa registrou contornos de paredes e marcas curvas perto dos obstáculos móveis. Quando um novo raio atravessa uma célula sem encontrar obstáculo, a evidência livre pode reduzir uma marca antiga. Mesmo assim, a grade acumula leituras de momentos diferentes. O método não identifica quais objetos se movem. A sala superior esquerda permaneceu pouco observada neste ensaio, mas o teste B alcançou essa região.

## 5:51 a 6:23 | Eficiência e eficácia

O Estático B observou 96,59 metros quadrados em 43,47 metros de percurso. O Dinâmico B observou 95,65 metros quadrados em 32,93 metros. As duas poses B ampliaram a observação em relação aos testes A. O tempo de mapeamento mede somente a atualização da grade. Ele não inclui comunicação, navegação nem geração de gráficos. Os mapas mostram estruturas coerentes nas regiões visitadas. Sem um mapa de referência, este trabalho não calcula erro geométrico absoluto.

## 6:23 a 6:48 | Conclusão

Os sete testes produziram mapas, rotas e capturas incrementais. A célula de 0,10 metro preservou os obstáculos internos com custo menor que o da grade fina. As duas poses em cada cena ampliaram a área observada. A navegação reativa ainda repetiu trechos, e os objetos móveis deixaram rastros. Uma escolha de fronteiras e um modelo temporal de ocupação poderiam melhorar a exploração e a representação da cena dinâmica.

## Como acrescentar a voz

Grave a narração em um arquivo `narracao.wav`, com duração próxima de 6:48. No terminal, dentro da pasta `TP 3`, execute:

```bash
ffmpeg -i video_tp3_sem_narracao.mp4 -i narracao.wav -c:v copy -c:a aac -b:a 192k -af apad -shortest video_tp3_final.mp4
```

Abra `video_tp3_final.mp4` e confira se a fala acompanha as imagens. Se uma parte terminar cedo, deixe uma pausa até a próxima imagem. Se a fala ultrapassar o intervalo, grave novamente o trecho correspondente. O vídeo final deve permanecer abaixo de oito minutos.
