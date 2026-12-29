# Gesture Lightgun no RetroBat (Windows)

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

## Passo a passo sugerido

1. Instale Python 3.10+ e as dependências (veja o README).
2. Teste com `python -m gesture_lightgun --dry-run` e calibre
   (`--calibrate`) apontando para os cantos da TV/monitor.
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
