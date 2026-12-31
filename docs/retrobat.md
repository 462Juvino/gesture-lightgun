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
3. Rode `python -m gesture_lightgun` (ou o atalho **Mão na Mira**);
   a preview abre pequena no canto — não feche, e clique na janela
   do jogo p/ o clique cair nele (a preview mostra `FOCO: ...`).
4. Abra o RetroBat e um jogo de tiro (Duck Hunt, Point Blank, House of
   the Dead 2...). Se a mira não seguir, confira se nenhum outro mouse/
   arma dedicada está na frente na ordem de jogadores — armas dedicadas
   têm prioridade sobre mouse genérico no RetroBat.
5. Ligue o crosshair do emulador.

## Duck Hunt (NES) no RetroBat — config exata (v0.12)

Sintoma corrigido: preview dizia "atirar", jogo não atirava e não
aparecia mira. Três causas, nesta ordem:

1. **Driver de entrada errado.** O Mão na Mira é um mouse do sistema
   (SendInput, sem identidade de dispositivo). O driver `raw` do
   RetroArch lê cada mouse físico pelo Raw Input e **ignora** o mouse
   injetado; quem lê o cursor do sistema é o **`dinput`** (1 jogador).
   No RetroArch: **Settings → Drivers → Input = `dinput`** (reinicie
   o RetroArch depois; vídeo nunca `sdl2` com esse driver).
2. **Clique instantâneo** (down+up no mesmo ms) some entre frames do
   emulador. Desde a v0.12 o clique segura ~80ms e leva a posição
   absoluta junto do botão.
3. **Preview na frente**: abria grande no centro e recebia o clique.
   Agora abre pequena no canto, e a preview mostra `FOCO: ...` —
   tem que estar o nome do jogo; se estiver preview/console,
   **clique na janela do jogo** antes de atirar.

Config do jogo (uma vez):

1. RetroBat: Duck Hunt → opções do jogo → **Advanced Game Options →
   Guns → Enable Gun = ON** e **Crosshair = ON** (é a setinha/mira;
   sem isso atira sem ver onde).
2. Core **FCEUmm** (padrão NES do RetroBat). Com o jogo aberto,
   menu rápido do RetroArch (F1): **Controls → Port 1 = Gamepad**,
   **Port 2 Controls → Device Type = Zapper** (Zapper é sempre na
   porta 2; controle na 1 escolhe Game A/B e dá Start).
3. **Core Options**: `Zapper Mode = Crosshair light gun` e
   `Show Crosshair = enabled`. Se a mira não seguir, em
   **Port 2 Controls → Mouse Index** escolha o mouse do sistema
   (índice 0 na maioria dos PCs).
4. Ordem de abrir: Mão na Mira primeiro (atalho na área de
   trabalho), levante a mão da mira p/ travar, depois RetroBat →
   Duck Hunt, **clique na janela do jogo** uma vez. ✊ mira segue,
   ✋ abriu atira, outra mão encosta recarrega (Duck Hunt nem
   precisa), 👍 Start.

Se mesmo assim não atirar: confira na preview a linha `FOCO:` e o
aviso no console ao atirar; jogo rodando como administrador exige
Mão na Mira também como administrador (limite do Windows/UIPI).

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
- **Atira na preview, jogo não vê / sem mira (Duck Hunt)** → driver
  de entrada `dinput` + Enable Gun/Crosshair + Zapper na porta 2:
  veja "Duck Hunt (NES) no RetroBat — config exata" acima.
