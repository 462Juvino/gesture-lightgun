# Mão na Mira (Gesture Lightgun) no RetroBat (Windows)

## Como ele se conecta (v0.1)

No Windows, esta versão usa **SendInput** com coordenadas absolutas: o
programa move o cursor do sistema e clica. Para o RetroBat, isso aparece
como um **mouse comum** — e mouse comum já pode ser a arma do jogador 1
nos jogos da lista de lightgun (o RetroBat habilita a gun automaticamente
ao lançar, com gatilho = clique esquerdo, reload/ação = direito,
start = tecla 1, coin = tecla 5 — exatamente o nosso mapeamento).

**Limite honesto:** SendInput não tem identidade de dispositivo no
Raw Input. Consequências:

- **1 jogador:** funciona na maioria — RetroArch, Dolphin emulado,
  DuckStation 1P, MAME 1P, Flycast 1P, Hypseus.
- **2+ jogadores, TeknoParrot e DemulShooter/U-Shoot:** não enxergam um
  "dispositivo" para atribuir ao P2. Isso exige um driver HID virtual de
  verdade (UMDF2/VHF), que está no roadmap — não prometa multi no
  Windows com esta versão.

## Gestos (padrão dos jogos de câmera)

| Gesto | O que faz |
|---|---|
| ✊ **punho fechado** | **mira** pelo centro da palma, proporcional 1:1 — centro da câmera = centro da tela, seguindo a mão sem offset/ímã |
| ✋ **abriu a mão** | **atirar** (clique esquerdo), uma vez por abertura |
| 🙏 duas mãos **abertas** juntas no peito, seguradas 2,5s | **pausa** deliberada (mirar nunca pausa) |
| 🎨 objeto colorido na mão (`--color ...`, opcional) | **mira** pelo centro do objeto; flick dele pra cima **atira** |
| ✊+✋ outra mão encosta no punho que mira (toque breve) | **recarregar** (clique direito/fora da tela), uma vez; afastar rearma |
| ✋⬆ mão da mira **aberta pra cima**, segurada 0,7s | **abre/fecha o menu de gestos** (ajuda) na preview; repetir fecha |
| 👍 joinha segurado 0,5s | **Start** (tecla 1), uma vez |
| 👎 polegar pra baixo segurado 0,5s | **Coin** (tecla 5), uma vez |

**Menu (tecla M alterna jogo/menu):** mão aberta sobre o botão arma,
fechar clica; chegar já de punho fechado não faz nada, coçar desarma,
✊⬆ punho alto segurado volta (Esc). Pinça e recuo só como opção
(`--shoot-mode pinch|recoil|both`); padrão é `open`.

**Mão principal travada (v0.7):** ao abrir, levante a mão da mira e
segure um instante (ou fixe com `--main-hand direita|esquerda` /
`"main_hand"` no config). Mira e menu são só dela; a outra mão só
recarrega/pausa e nunca rouba a mira — se a mão da mira some, espera
a mesma voltar. Tecla **h** na preview troca/recalibra a mão.


## Passo a passo sugerido

1. Instale Python 3.10+ e as dependências (veja o README).
2. Teste com `python -m gesture_lightgun --dry-run` e calibre
   (`--calibrate`) apontando para os cantos da TV/monitor.
   Mira por objeto colorido na mão: `--dry-run --color vermelho`
   (ou `--calibrate-color` pra amostrar a cor real do objeto).
3. Rode `python -m gesture_lightgun` e deixe a janela de preview aberta
   (pode minimizar depois de calibrar; não feche).
4. Abra o RetroBat e um jogo de tiro (Duck Hunt, Point Blank, House of
   the Dead 2...). Se a mira não seguir, confira se nenhum outro mouse/
   arma dedicada está na frente na ordem de jogadores — armas dedicadas
   têm prioridade sobre mouse genérico no RetroBat.
5. Ligue o crosshair do emulador.

## Wii no Dolphin (RetroBat)

Wii Remote emulado, *Motion Simulation → Point = Cursor* absoluto,
B = clique esquerdo, A = clique direito, shake num botão sobrando.
Não misture com *Motion Input → Point* (giroscópio), senão a mira briga.

## Problemas comuns

- **Janela do jogo não recebe clique** → se o emulador roda como
  administrador, rode o Gesture Lightgun como administrador também
  (limite do Windows/UIPI).
- **Mira só anda num monitor** → a coordenada absoluta cobre a área de
  trabalho virtual inteira; calibre na tela onde o jogo roda.
- **MediaPipe pediu modelo** → baixe o `hand_landmarker.task` como diz o
  README.
