ESPAÇO INEFÁVEL

Pacote de Produção com IA

Especificação completa e briefs de tarefa para delegar a IAs

12/11/2026

PARTE 1 — COMO USAR ESTE PACOTE

Este documento é a fonte única de verdade do jogo ESPAÇO INEFÁVEL: um jogo

TOP-DOWN de sobrevivência em ondas infinitas feito em Python + Pygame, no qual o

jogador protege o Robô — a máquina do tempo danificada — no centro do mapa contra

anomalias temporais que chegam de todas as direções. O objetivo do pacote é permitir

que várias IAs construam o jogo em tarefas pequenas, sem que cada uma invente

coisas diferentes. Este pacote substitui integralmente o pacote anterior; qualquer

resquício daquele documento deve ser descartado.

Regras de ouro

Este documento vence. Se qualquer IA sugerir algo que contradiz a especificação, a

especificação ganha. Registre exceções aprovadas aqui mesmo (Parte 6.3).

Nunca peça “faça o jogo”. Entregue UMA tarefa por vez, na ordem das fases (T1 a

T16).

Toda conversa com uma IA de código começa com o Bloco de Contexto Padrão (Parte

2\) colado no início, seguido do prompt pronto do brief da tarefa (Parte 4).

Quando o brief disser “cole junto”, cole também as seções da especificação indicadas;

a IA precisa dos números corretos.

Ao receber código da IA: salve o arquivo na pasta exata indicada, rode o jogo, confira

os critérios de aceite do brief. Só então comece a próxima tarefa.

Se uma tarefa nova quebrar porque depende de outra, volte à IA que fez a tarefa

anterior com a mensagem de erro completa e o código atual do arquivo.

Salve uma cópia deste documento como texto simples com o nome SPEC.md na raiz

do projeto; ferramentas de código que leem o repositório usam esse arquivo como

referência.

Os sprites de Caleb, Eva e Robô já existem (folha em pixel art 16x16). Primeiro passo

de assets: recortar a folha em PNGs individuais seguindo a convenção da seção 3.6

(pode ser em editor de imagem ou por um script simples pedido à IA de código — ver

T1). Sprites restantes, música e efeitos são produzidos por IAs de imagem e de áudio

(Parte 5), usando a folha existente como referência de estilo anexada ao pedido.

PARTE 2 — BLOCO DE CONTEXTO PADRÃO (cole no início de TODA conversa com

IA de código)

PROMPT PRONTO

"Você está ajudando a construir ESPAÇO INEFÁVEL, um jogo em Python 3.10 ou

superior com Pygame 2.5 ou superior (única dependência). Perspectiva TOP-DOWN.

Gênero: sobrevivência de ondas infinitas com defesa de núcleo central, SEM

pathfinding. Janela fixa 1280x720, 60 FPS com delta time, sprites base 16x16

renderizados em escala 2 (tile efetivo de 32px), mapa de uma tela só, câmera estática

com shake. História: o salto no tempo falhou e Caleb, Eva e o Robô caíram no Espaço

Inefável, uma dimensão fora do tempo; o Robô, que é a máquina do tempo danificada,

ficou no centro (640, 360) com 1000 de vida; anomalias temporais surgem de 8 fendas

nas bordas e marcham até ele para consumi-lo; inimigo que colide com uma torre para

e a ataca até destruí-la, depois segue, sem rota alternativa. Jogador: Caleb por padrão

(Caleb e Eva selecionáveis no menu, mesmos controles e stats), WASD para mover,

mira pelo mouse, ataque com clique esquerdo, dash com Espaço, interação com E.

Coleta fragmentos e essências dos inimigos, compra 4 tiers de arma na Bancada de

Armas, constrói 3 tipos de torre e melhora o Robô na Bancada de Engenharia. Nova

onda a cada 60 segundos, HP escalando por 1.15^(onda-1), onda de boss (Devorador

de Tempos) a cada 5. Derrota: Robô destruído. Sem save, sem multiplayer, sem scroll

de mapa. TODOS os números de balanceamento ficam em config/balance.py; nenhum

número mágico espalhado pelo código. Estrutura de pastas: main.py na raiz; config/

(settings.py, balance.py); core/ (game.py, state\_manager.py); entities/ (player.py,

time\_machine.py, enemy.py, enemy\_types.py, tower.py, tower\_types.py, projectile.py,

drop.py, spawner.py); systems/ (wave\_manager.py, economy.py, upgrade\_system.py,

build\_system.py, combat.py, particles.py); ui/ (hud.py, menus.py, build\_menu.py,

fonts.py); world/ (world\_map.py, camera.py); utils/ (sprite\_loader.py, animation.py,

audio.py); assets/ (sprites/ com as pastas player, enemies, towers, machine, projectiles,

drops, benches, tiles, ui; audio/ com music e sfx; fonts/). Nomes de variáveis e funções

em inglês; comentários em português. Sempre entregue o arquivo completo pronto

para salvar, nunca trechos com '...'."

PARTE 3 — ESPECIFICAÇÃO COMPLETA DO JOGO

3.1. Visão e história

Premissa: Caleb e Eva ativaram o Robô, a máquina do tempo, para a primeira viagem

tripulada no tempo. O salto falhou: em vez de aterrissar no passado, os três caíram no

ESPAÇO INEFÁVEL, uma dimensão impossível fora do tempo, uma plataforma

flutuante no vácuo onde fragmentos de todas as épocas colidem. O Robô ficou

danificado no centro. Anomalias de tempo corrompido sentem a energia dele, emergem

de fendas temporais nas bordas e marcham até o centro para consumi-lo. O jogador

defende o Robô, coleta recursos das anomalias destruídas, evolui armas e constrói

defesas. A cada onda os inimigos ficam mais fortes. Derrota: Robô a 0 de vida. Não

existe vitória; o placar registra ondas sobrevividas, abates e tempo.

Loop (repete para sempre): (1) intervalo de 60 segundos entre ondas para coletar

drops, reparar o Robô, gastar recursos em bancadas e construir torres; (2) a onda

começa, anomalias saem das fendas das bordas; (3) combate; (4) a onda termina

quando todos os inimigos da leva morrem; (5) repete com a onda seguinte mais forte.

3.2. Decisões técnicas

Decisão | Valor

Linguagem / versão | Python 3.10 ou superior

Biblioteca | Pygame 2.5 ou superior (única dependência, sem numpy)

Perspectiva | Top-down

Janela | 1280x720, fixa, câmera estática

FPS | 60, com delta time

Sprites | Pixel art base 16x16, renderizados em escala 2 (tile efetivo de 32px)

Tile | 32x32 px efetivos, grid de 40x22.5 células

Centro do mapa | (640, 360)

Colisão | Rect e círculos (distância), sem engine física

Números do jogo | todos em config/balance.py

Decisões de simplicidade: torres NÃO bloqueiam por pathfinding (inimigo colide, para e

ataca a torre); decoração não colide, só impede construção; sem save/load, multiplayer,

scroll ou skins na v1.

3.3. Estrutura de arquivos

espaco-inefavel/ ├── main.py ├── requirements.txt ├── README.md ├── config/

(\_\_init\_\_.py, settings.py, balance.py) ├── core/ (\_\_init\_\_.py, game.py,

state\_manager.py) ├── entities/ (\_\_init\_\_.py, player.py, time\_machine.py, enemy.py,

enemy\_types.py, │ tower.py, tower\_types.py, projectile.py, drop.py, spawner.py) ├──

systems/ (\_\_init\_\_.py, wave\_manager.py, economy.py, upgrade\_system.py, │

build\_system.py, combat.py, particles.py) ├── ui/ (\_\_init\_\_.py, hud.py, menus.py,

build\_menu.py, fonts.py) ├── world/ (\_\_init\_\_.py, world\_map.py, camera.py) ├── utils/

(\_\_init\_\_.py, sprite\_loader.py, animation.py, audio.py) └── assets/ (sprites/: player,

enemies, towers, machine, projectiles, drops, benches, tiles, ui | audio/: music, sfx |

fonts/)

3.4. Dossiê por arquivo

Raiz: main.py, ponto de entrada, inicializa o Pygame, cria a janela com título ESPAÇO

INEFÁVEL e roda o Game (cerca de 40 linhas); requirements.txt com pygame>=2.5.0;

README.md com como rodar, controles, estrutura e convenção de sprites.

config/settings.py: constantes de janela, FPS, escala de sprites, tile, centro, cores,

camadas de renderização e caminhos de assets; nada de regra de jogo.

config/balance.py: coração do balanceamento; todo HP, dano, velocidade, custo,

cooldown, taxa de drop e fórmula de escala, em dicionários/constantes nomeados.

core/game.py: classe Game, dona do loop; eventos, update do estado atual e desenho

em camadas (chão, drops, bancadas/torres/Robô, inimigos, jogador, projéteis,

partículas, HUD).

core/state\_manager.py: 4 estados (MENU, PLAYING, PAUSED, GAME\_OVER), cada

um com handle\_events, update e draw.

entities/player.py: classe Player para Caleb (e Eva, selecionável no menu, mesmos

controles e stats); movimento 8 direções por WASD, mira pelo mouse, ataque no clique

esquerdo conforme arma equipada, dash no Espaço, HP, interação com E perto de

bancadas e do Robô, animação por estado e direção.

entities/time\_machine.py: classe TimeMachine que representa o Robô no centro; HP, 4

estágios visuais de dano (100-75%, 75-50%, 50-25%, 25-0%) mais destruído, dano de

inimigos com cooldown individual, reparo segurando E (custa fragmentos), upgrade de

HP máximo, alerta abaixo de 25%.

entities/enemy.py: classe base; alvo padrão o Robô; steering ao centro com separação

leve entre inimigos; colisão com torre: para e ataca até destruí-la, depois segue;

alcance com cooldown; HP; knockback opcional; drop ao morrer; animação.

entities/enemy\_types.py: subclasses que só variam stats e um pequeno

comportamento (6 tipos: Sombra Rastejante, Cintila, Encorpado, Cuspidor do Vazio,

Caçador, Devorador de Tempos; seção 3.5).

entities/tower.py: base; posição em célula do grid, HP, alcance, cadência, alvo mais

próximo em alcance, dispara projétil, pode ser destruída.

entities/tower\_types.py: Torreta de Detritos, Besta de Fenda, Totem Estabilizador.

entities/projectile.py: genérico para jogador, torres e inimigos atiradores; origem,

velocidade, dano, tempo de vida, grupo de alvos válido, sprite rotacionado.

entities/drop.py: fragmento e essência no chão; ímã (desliza até o jogador quando

perto); coleta por contato; expira em 30s; no fim da onda o raio de sucção aumenta.

entities/spawner.py: 8 fendas temporais de spawn nas bordas com efeito de

surgimento; fila da onda atual e intervalo entre spawns.

systems/wave\_manager.py: countdown do intervalo, composição da onda N, aplicação

das escalas, onda de boss, eventos de início/fim de onda.

systems/economy.py: carteira de fragmentos e essências; pode\_comprar e gastar;

ganho por coleta; totais para estatísticas.

systems/upgrade\_system.py: tiers de arma, +HP máximo do jogador, +velocidade,

reparo e upgrade do Robô; pré-requisitos e custos de balance.py.

systems/build\_system.py: modo construção; preview na célula sob o mouse; validação

(célula livre, zonas permitidas, recursos); posicionamento; remoção com reembolso de

50%; lista de torres ativas.

systems/combat.py: colisão projétil-alvo, ataques corpo a corpo, aplicação de dano, i

frames, número de dano flutuante, morte com drop.

systems/particles.py: partículas de impacto e morte, screen shake, flash branco no

sprite atingido, números de dano que sobem e somem.

ui/hud.py: HP do jogador, barra grande do Robô, recursos, onda atual e countdown da

próxima, arma equipada, dica de teclas.

ui/menus.py: menu inicial (título ESPAÇO INEFÁVEL, seleção entre Caleb e Eva, jogar,

controles, sair), pausa (ESC), game over com estatísticas (ondas, abates, tempo,

fragmentos coletados), reiniciar e menu.

ui/build\_menu.py: painel aberto ao interagir com bancada; upgrades e torres com custo;

teclas 1-6 e clique; feedback de recurso insuficiente.

ui/fonts.py: carregador de fontes com fallback.

world/world\_map.py: mapa único; plataforma flutuante de solo estável cercada por

borda de vácuo, decoração (cristais, detritos, pedras), plataforma central 5x5 células

reservada ao Robô, posições fixas das duas bancadas, 8 fendas temporais nas bordas,

células livres para construção.

world/camera.py: câmera fixa com shake.

utils/sprite\_loader.py: carregamento com cache, conversão alpha, escala pixel art,

placeholders quando o arquivo falta.

utils/animation.py: frames, fps por animação, loop ou execução única, troca por estado.

utils/audio.py: música por estado, play\_sfx sem bloquear, volume, tolerância a arquivos

ausentes.

3.5. Regras dos sistemas com números

Todos os números entram em balance.py como ponto de partida.

Ondas

Intervalo de 60s; a primeira começa 45s após o início; quantidade da onda N = 4 + 3xN

inimigos; janela de spawn de 25 + 2xN segundos; HP escala por 1.15^(N-1); dano por

1.08^(N-1); velocidade limitada a x1.5; onda múltipla de 5 é boss (um Devorador de

Tempos extra com HP x10).

Composição das ondas

Onda | Composição | Novidade

1 | Sombras Rastejantes | primeira onda

3 | Sombras + Cintilas | Cintila, rápida e frágil

5 | mix + Devorador de Tempos | boss

8 | + Cuspidores do Vazio | atirador que acerta o jogador de longe

12 | + Caçadores | caçam o jogador em vez do Robô

Inimigos (valores base antes da escala)

Tipo | HP | Dano | Velocidade (px/s) | Recompensa

Sombra Rastejante | 30 | 5 | 60 | 2 fragmentos

Cintila | 18 | 3 | 130 | 2 fragmentos

Encorpado | 120 | 15 | 45 | 6 fragmentos

Cuspidor do Vazio | 25 | 8 à distância | 70 | 4 fragmentos

Caçador | 40 | 6 | 110 | 5 fragmentos

Devorador de Tempos (boss) | 600 | 30 | 40 | 30 fragmentos + 1 essência

Jogador

HP 100; dash x3 de velocidade por 0,15s com cooldown de 2s; i-frames após dano;

reaparece na plataforma central em 5s sem custo. A partir da onda 10, 2% de chance

de essência por inimigo.

Armas (4 tiers na Bancada de Armas)

Tier | Arma | Tipo | Dano | Cadência | Alcance (px) | Custo

1 | Lâmina de fragmento | corpo a corpo | 15 | 1,2/s | 55 | inicial

2 | Bastão de fenda | corpo a corpo | 24 | 1,5/s | 80 | 60 fragmentos

3 | Disparador temporal | projétil | 18 | 2,5/s | 260 | 150 fragmentos

4 | Lança de plasma | projétil perfurante | 38 | 2,0/s | 320 | 320 fragmentos + 2

essências

Robô (máquina do tempo)

HP 1000 no centro (640, 360); reparo segurando E: 1 fragmento = 12 HP; upgrade de

+400 de HP máximo por 120 fragmentos, custo x1,5 por nível.

Torres

Torre | Custo | HP | Efeito | Alcance

Torreta de Detritos | 55 fragmentos | 120 | dano 9, 1,0/s | 160

Besta de Fenda | 130 fragmentos + 1 essência | 150 | dano 22, 1,8/s | 240

Totem Estabilizador | 80 fragmentos | 100 | reduz a velocidade dos inimigos em 40% |

raio 130

Construção proibida na plataforma central (5x5 células) e sobre as bancadas; remoção

reembolsa 50%.

Bancadas

Posições fixas no mapa, interação com E: Bancada de Armas (tiers de arma, +HP do

jogador, +velocidade) e Bancada de Engenharia (destravar e construir torres, reparar e

melhorar o Robô).

3.6. Assets necessários e convenção de sprites

A folha de sprites base 16x16 já existe e contém Caleb, Eva, o Robô e uma garota sem

nome (personagem reservada para uso futuro; não entra na v1). Primeiro passo:

recortar a folha em PNGs individuais de 16x16, mantendo a convenção abaixo. Todos

os sprites são renderizados em escala 2 (tile efetivo de 32px).

Convenção de nomes: entidade\_estado\_direção\_frame. Exemplos:

player\_idle\_down\_0.png (player = caleb ou eva), shadow\_walk\_side\_3.png,

turret\_fire\_0.png. Todos os PNGs em pixel art, fundo transparente, 16x16 px para

entidades comuns (o Devorador de Tempos usa 32x32 e o Robô 48x48). Direções:

down, up, side (o espelho horizontal cobre o lado oposto).

Categoria | Arquivos esperados | Notas

Jogador | caleb\_idle/walk/attack/dash/hurt por direção (4 frames cada); eva\_ (mesmo

conjunto) | recortados da folha 16x16; armas trocam só a cor do detalhe

Inimigos | shadow, flicker, embodied, void\_spitter, hunter, devourer: spawn/walk/attack/

death | 2 a 4 frames por animação

Torres | turret\_debris, rift\_ballista, stabilizer\_totem: idle/fire/destroyed | base fixa + topo

girável

Robô (máquina do tempo) | machine\_stage\_0..4 e machine\_destroyed | 5 estágios +

destruída; 48x48 px

Projéteis e drops | projectile\_shard/bolt/plasma; drop\_fragment, drop\_essence | 8x8 px

drops, brilho pulsante

Tiles e decoração | tile\_void\_edge, tile\_platform, tiles de chão, cristais, detritos, pedras,

fenda temporal (portal\_fx) | sem colisão na decoração

Bancadas e UI | bench\_arms, bench\_engine, hud\_frame | sprites 16x16 da folha como

referência de estilo

Áudio | music\_menu.ogg, music\_game.ogg, music\_boss.ogg; sfx de tiro, hit, morte,

drop, construção, alarme | loop limpo nas músicas

PARTE 4 — BRIEFS DE TAREFA (T1 a T16)

Entregue as tarefas em ordem. Em cada brief: objetivo, arquivos tocados, o que colar

junto e o prompt pronto. Critérios de aceite valem como teste manual antes de avançar.

T1 — Esqueleto do projeto, janela e recorte da folha de sprites

Arquivos: espaco-inefavel/

Cole junto: Parte 3.3 inteira; Parte 3.6 (convenção de sprites)

PROMPT PRONTO

Crie a estrutura de pastas da seção 3.3, um main.py de cerca de 40 linhas que inicializa

o Pygame, cria uma janela fixa de 1280x720 com título ESPAÇO INEFÁVEL, trava em

60 FPS com delta time e fecha com o X da janela ou ESC. Crie também

requirements.txt (pygame>=2.5.0) e todos os \_\_init\_\_.py vazios. Em utils/

sprite\_loader.py, implemente o carregamento com cache, conversão alpha, escala 2

(16x16 -> 32px) e placeholders quando o arquivo falta. Escreva também um script

simples (tools/cut\_sprites.py) que recorta a folha de sprites 16x16 existente (Caleb,

Eva, Robô e garota sem nome) em PNGs individuais na pasta assets/sprites/player e

assets/sprites/machine, seguindo a convenção de nomes da seção 3.6. Use

placeholders simples (retângulos coloridos) onde faltar sprite.

Critérios de aceite: Roda sem erro; janela 1280x720 abre e fecha; folha recortada gera

os PNGs individuais com os nomes da convenção.

T2 — config/settings.py e balance.py

Arquivos: config/settings.py, config/balance.py

Cole junto: Partes 3.4 e 3.5

PROMPT PRONTO

Escreva config/settings.py (constantes de janela, FPS, escala de sprites, tile 32, centro

640x360, cores, camadas de renderização, caminhos de assets) e config/balance.py

com TODOS os números da seção 3.5: ondas, escalas 1.15^(N-1) e 1.08^(N-1), os 6

inimigos, jogador, 4 armas, Robô, 3 torres e custos. Importe settings em balance

somente se necessário; nada de números mágicos fora daqui.

Critérios de aceite: python -c "import config.balance" funciona; toda constante da seção

3.5 está presente e nomeada.

T3 — Game loop e StateManager

Arquivos: core/game.py, core/state\_manager.py

Cole junto: Parte 3.4 (core)

PROMPT PRONTO

Implemente a classe Game (dona do loop: eventos, update do estado atual, desenho

em camadas na ordem da seção 3.4) e o StateManager com 4 estados (MENU,

PLAYING, PAUSED, GAME\_OVER), cada um com handle\_events, update e draw.

ESC alterna pausa dentro de PLAYING.

Critérios de aceite: Troca de estados por teclas de teste funciona; loop estável a 60

FPS.

T4 — Mapa e câmera

Arquivos: world/world\_map.py, world/camera.py

Cole junto: Partes 3.4 e 3.5 (plataforma central e bancadas)

PROMPT PRONTO

Construa o mapa único TOP-DOWN: plataforma flutuante de solo estável cercada por

borda de vácuo, tiles 32x32, decoração (cristais, detritos, pedras) sem colisão,

plataforma central de 5x5 células em torno de (640,360) reservada ao Robô, posições

fixas das duas bancadas, 8 fendas temporais nas bordas e lista de células livres para

construção. Implemente a câmera fixa com shake (intensidade e duração em

balance.py).

Critérios de aceite: Mapa desenha uma tela só; células da plataforma central marcadas

como proibidas; fendas posicionadas nas 8 bordas.

T5 — Jogador (Caleb e Eva)

Arquivos: entities/player.py

Cole junto: Parte 3.5 (Jogador)

PROMPT PRONTO

Implemente a classe Player: movimento 8 direções por WASD normalizado, mira pelo

mouse, HP 100, dash no Espaço (x3 de velocidade por 0,15s, cooldown 2s), interação

com E perto de bancadas e do Robô, ataque no clique esquerdo conforme arma

equipada, animação por estado e direção usando utils/sprite\_loader e utils/animation

com os sprites recortados da folha (caleb\_ e eva\_, mesmos stats).

Critérios de aceite: Movimento fluido, dash com cooldown visível, sprite vira conforme a

mira; seleção de personagem carrega o conjunto certo de sprites.

T6 — O Robô (máquina do tempo)

Arquivos: entities/time\_machine.py

Cole junto: Parte 3.5 (Robô)

PROMPT PRONTO

Implemente a classe TimeMachine no centro (640,360) com HP 1000 em balance.py, 4

estágios visuais de dano (100-75%, 75-50%, 50-25%, 25-0%) mais destruído, método

de dano com cooldown individual por inimigo, reparo segurando E (1 fragmento = 12

HP), upgrade de HP máximo (+400 por 120 fragmentos, x1,5 por nível) e alerta visual

abaixo de 25%.

Critérios de aceite: Estágio visual muda conforme HP; reparo consome fragmentos e

não passa do máximo.

T7 — Base de inimigos e spawner

Arquivos: entities/enemy.py, entities/spawner.py

Cole junto: Parte 3.4 (enemy, spawner)

PROMPT PRONTO

Implemente a classe base Enemy: alvo padrão o Robô, steering ao centro com

separação leve entre inimigos, colisão com torre (para e ataca até destruí-la, depois

segue), alcance com cooldown, HP, knockback opcional, drop ao morrer. Implemente o

Spawner com 8 fendas temporais nas bordas com efeito de surgimento, fila da onda

atual e intervalo entre spawns.

Critérios de aceite: Inimigos de teste saem das 8 fendas e chegam ao centro; param

para atacar torres de teste.

T8 — Tipos de inimigos

Arquivos: entities/enemy\_types.py

Cole junto: Partes 3.4 e 3.5 (tabela de inimigos)

PROMPT PRONTO

Crie as 6 subclasses de Enemy que só variam stats e um pequeno comportamento:

Sombra Rastejante (30 HP, 5 dano, 60 px/s, 2 fragmentos), Cintila (18/3/130/2),

Encorpado (120/15/45/6), Cuspidor do Vazio (25/8 à distância/70/4, atira projétil no

jogador), Caçador (40/6/110/5, caça o jogador em vez do Robô) e Devorador de

Tempos (600/30/40, boss, 30 fragmentos + 1 essência). Todos os números vêm de

balance.py.

Critérios de aceite: Cada tipo se comporta conforme a tabela; Cuspidor do Vazio atira,

Caçador persegue o jogador.

T9 — Projéteis e combate

Arquivos: entities/projectile.py, systems/combat.py

Cole junto: Parte 3.4 (projectile, combat)

PROMPT PRONTO

Implemente o projétil genérico (origem, velocidade, dano, tempo de vida, grupo de

alvos válido, sprite rotacionado) e o sistema de combate: colisão projétil-alvo, ataques

corpo a corpo, aplicação de dano, i-frames do jogador, números de dano flutuante e

morte com drop.

Critérios de aceite: Projéteis acertam só o grupo válido; números de dano sobem e

somem.

T10 — Drops e economia

Arquivos: entities/drop.py, systems/economy.py

Cole junto: Parte 3.5 (inimigos, onda 10)

PROMPT PRONTO

Implemente fragmentos e essências no chão: ímã (desliza até o jogador quando perto),

coleta por contato, expiração em 30s, raio de sucção maior no fim da onda. Implemente

a carteira de fragmentos e essências com pode\_comprar, gastar, ganho por coleta e

totais para estatísticas. A partir da onda 10, 2% de chance de essência por inimigo.

Critérios de aceite: Drops são atraídos e coletados; saldo muda corretamente.

T11 — Ondas

Arquivos: systems/wave\_manager.py

Cole junto: Parte 3.5 (Ondas e Composição)

PROMPT PRONTO

Implemente o WaveManager: countdown do intervalo (primeira onda 45s após o início,

depois 60s), composição da onda N (quantidade 4 + 3xN, janela de spawn 25 + 2xN

segundos), escalas de HP 1.15^(N-1) e dano 1.08^(N-1), velocidade limitada a x1.5,

onda múltipla de 5 com Devorador de Tempos extra de HP x10, eventos de início/fim

de onda e composição crescente conforme a tabela da seção 3.5.

Critérios de aceite: Ondas escalam, boss aparece nas múltiplas de 5, countdown visível

no HUD de teste.

T12 — Armas e upgrades do jogador

Arquivos: systems/upgrade\_system.py, ui/build\_menu.py

Cole junto: Parte 3.5 (Armas, Jogador, Bancadas)

PROMPT PRONTO

Implemente os 4 tiers de arma (Lâmina de fragmento 15 dano/1,2s/55 px; Bastão de

fenda 24/1,5s/80; Disparador temporal 18/2,5s/260; Lança de plasma 38/2,0s/320

perfurante) com os custos da tabela, os upgrades de +HP máximo e +velocidade do

jogador, o painel da Bancada de Armas (teclas 1-6 e clique, feedback de recurso

insuficiente) e os pré-requisitos de balance.py.

Critérios de aceite: Comprar tier troca a arma e o ataque; recurso insuficiente dá

feedback claro.

T13 — Torres e construção

Arquivos: entities/tower.py, entities/tower\_types.py, systems/build\_system.py

Cole junto: Parte 3.5 (Torres)

PROMPT PRONTO

Implemente a base de torre (célula do grid, HP, alcance, cadência, alvo mais próximo

em alcance, dispara projétil, pode ser destruída) e os 3 tipos: Torreta de Detritos (55

fragmentos, 120 HP, dano 9/1,0s, alcance 160), Besta de Fenda (130 frag + 1

essência, 150 HP, dano 22/1,8s, alcance 240) e Totem Estabilizador (80 frag, 100 HP,

reduz velocidade dos inimigos em 40%, raio 130). Modo construção com preview na

célula sob o mouse, validação (célula livre, fora da plataforma central 5x5 e das

bancadas, recursos suficientes) e remoção com reembolso de 50% pela Bancada de

Engenharia.

Critérios de aceite: Constrói, atira, pode ser destruída e reembolsa 50%; construção

proibida é bloqueada.

T14 — HUD, menus e partículas

Arquivos: ui/hud.py, ui/menus.py, ui/fonts.py, systems/particles.py, utils/audio.py

Cole junto: Parte 3.4 (ui, particles, audio)

PROMPT PRONTO

Implemente o HUD (HP do jogador, barra grande do Robô, recursos, onda atual e

countdown, arma equipada, dica de teclas), os menus (inicial com título ESPAÇO

INEFÁVEL e seleção entre Caleb e Eva, jogar, controles, sair; pausa em ESC; game

over com ondas, abates, tempo e fragmentos coletados, reiniciar e menu), o carregador

de fontes com fallback, as partículas (impacto, morte, screen shake, flash branco,

números de dano) e o utilitário de áudio (música por estado, play\_sfx sem bloquear,

volume, tolerância a arquivos ausentes).

Critérios de aceite: Todos os estados têm tela própria; HUD reflete os valores reais do

jogo; seleção Caleb/Eva funciona.

T15 — Integração e polimento

Arquivos: todos os arquivos

Cole junto: Parte 3 inteira

PROMPT PRONTO

Integre todos os sistemas no Game: loop completo jogável do menu à derrota, derrota

quando o Robô chega a 0, reaparecimento do jogador na plataforma central em 5s sem

custo, placar com ondas sobrevividas, abates e tempo, screen shake nos impactos

grandes, alerta do Robô abaixo de 25%. Revise: nenhum número mágico fora de

balance.py.

Critérios de aceite: Uma partida completa roda sem erro do início à derrota; README

atualizado.

T16 — Revisão final e SPEC.md

Arquivos: repositório inteiro

Cole junto: Parte 1 (regra 7)

PROMPT PRONTO

Faça a revisão final: rode o jogo por 10 minutos, anote e corrija bugs de integração,

confira se balance.py contém todos os números, gere SPEC.md a partir deste

documento na raiz do projeto e verifique a lista de assets faltantes conforme a seção

3.6 (a folha 16x16 original já recortada cobre Caleb, Eva e Robô; os demais sprites vêm

da Parte 5).

Critérios de aceite: Checklist da seção 3.6 marcado; SPEC.md presente; jogo estável.

PARTE 5 — PROMPTS PARA IAs DE IMAGEM E ÁUDIO

Use a seção 3.6 como base e ANEXE a folha de sprites 16x16 existente a cada pedido

como referência de estilo (paleta, contorno e proporções). Gere um asset por prompt;

peça sempre fundo transparente e a convenção de nomes

entidade\_estado\_direção\_frame.

5.1. Sprites

PROMPT PRONTO — SPRITES

"Usando a folha de sprites 16x16 anexada como referência de estilo (mesma paleta,

contorno e proporções), crie os sprites dos personagens Caleb e Eva em pixel art

16x16, fundo transparente: animações idle, walk, attack, dash e hurt nas direções

down, up e side, 4 frames por animação, convenção de nomes

entidade\_estado\_direção\_frame (ex.: caleb\_walk\_side\_0.png, eva\_idle\_down\_2.png).

Mantenha Caleb e Eva visualmente distinguíveis (cor do detalhe do traje), com stats e

hitbox idênticos no jogo."

PROMPT PRONTO — SPRITES

"Usando a folha de sprites 16x16 anexada como referência de estilo, crie os 6 inimigos

de ESPAÇO INEFÁVEL em pixel art 16x16 (Devorador de Tempos 32x32), fundo

transparente, animações spawn, walk, attack e death (2 a 4 frames): Sombra

Rastejante (massa rasteira escura com rastro temporal), Cintila (fragmento luminoso

rápido e frágil que pisca), Encorpado (anomalia grande, lenta e densa), Cuspidor do

Vazio (lesma do vácuo que cospe rajadas), Caçador (silhueta humanoide veloz) e

Devorador de Tempos (boss de engrenagens e areia do tempo). Nomes: shadow/

flicker/embodied/void\_spitter/hunter/devourer + estado + frame."

PROMPT PRONTO — SPRITES

"Usando a folha de sprites 16x16 anexada (Robô) como referência de estilo, crie em

pixel art, fundo transparente: as 3 torres de ESPAÇO INEFÁVEL (turret\_debris,

rift\_ballista, stabilizer\_totem) com idle, fire e destroyed, base fixa e topo girável; o Robô

em 48x48 px como machine\_stage\_0 a machine\_stage\_4 (dano crescente, rachaduras

e faíscas temporais) e machine\_destroyed; os sprites de bancada bench\_arms e

bench\_engine; e a decoração da plataforma (cristais, detritos de épocas colidindo,

pedras, tile de vácuo na borda e fenda temporal portal\_fx com efeito de surgimento)."

5.2. Áudio

PROMPT PRONTO — ÁUDIO

"Trilhas em chiptune cósmico e atmosférico para ESPAÇO INEFÁVEL:

music\_menu.ogg (misteriosa, sensação de dimensão fora do tempo, loop limpo),

music\_game.ogg (tensão crescente a cada onda, loop limpo) e music\_boss.ogg

(percussão pesada e distorção temporal, loop limpo, para a chegada do Devorador de

Tempos). Sem vozes, sem cortes bruscos no loop, 44,1 kHz."

PROMPT PRONTO — ÁUDIO

"Efeitos sonoros curtos e secos para ESPAÇO INEFÁVEL: tiro de lâmina, bastão,

disparador temporal e lança de plasma; impacto e morte de inimigo; coleta de

fragmento e essência; construção e remoção de torre; reparo do Robô; alarme do Robô

abaixo de 25% de HP; dano do jogador; dash; fenda temporal abrindo; game over. Um

arquivo por efeito, formato .ogg."

PARTE 6 — FLUXO DE TRABALHO, QUALIDADE E EXCEÇÕES

6.1. Rotina por tarefa

Abra uma conversa nova (ou retome a da tarefa dependente) e cole o Bloco de

Contexto Padrão (Parte 2).

Cole o prompt pronto do brief (Parte 4) e as seções indicadas em “Cole junto”.

Salve cada arquivo entregue exatamente no caminho indicado; nunca aceite trechos

com '...'.

Rode o jogo e confira os critérios de aceite do brief; falhou, devolva a mensagem de

erro completa e o arquivo atual à mesma IA.

Aprovou, marque a tarefa como concluída no registro 6.3 e siga para a próxima.

6.2. Checklist de qualidade

Nenhum número mágico fora de config/balance.py.

Nomes de variáveis e funções em inglês; comentários em português.

Sem dependências além de pygame>=2.5.0.

Sprites carregam com placeholder quando o arquivo falta (utils/sprite\_loader.py), com

escala 2 aplicada a tudo.

A folha de sprites 16x16 está recortada e os sprites de Caleb, Eva e Robô carregam

corretamente.

O jogo roda do menu à derrota sem erro no console.

6.3. Registro de progresso e exceções

Tarefa | Status | IA usada | Observações / exceções aprovadas

T1 | pendente | |

T2 | pendente | |

T3 | pendente | |

T4 | pendente | |

T5 | pendente | |

T6 | pendente | |

T7 | pendente | |

T8 | pendente | |

T9 | pendente | |

T10 | pendente | |

T11 | pendente | |

T12 | pendente | |

T13 | pendente | |

T14 | pendente | |

T15 | pendente | |

T16 | pendente | |

