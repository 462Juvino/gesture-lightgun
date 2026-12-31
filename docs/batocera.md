# Mão na Mira (Gesture Lightgun) no Batocera (Linux)

## Como ele se conecta

O programa cria um dispositivo virtual via **uinput** chamado
`Gesture Lightgun P1`, com eixos absolutos `ABS_X/ABS_Y` (0..32767),
botões `BTN_LEFT` (gatilho), `BTN_RIGHT` (reload/ação), `BTN_MIDDLE`
(auxiliar) e teclas companheiras (`KEY_1` start, `KEY_5` coin,
`KEY_ESC` voltar). É o mesmo formato evdev que o Batocera lê das lightguns
dedicadas, então RetroArch (driver udev), MAME, Dolphin, DuckStation e
Flycast enxergam a mira absoluta por dispositivo.

> Ainda não estamos na lista curada de lightguns do Batocera, então o
> frontend pode nos tratar como mouse/pointer genérico: funciona para
> 1 jogador, mas sem ícone de arma nem configuração automática fina.
> O pedido de inclusão está no roadmap.

## Permissão em /dev/uinput

O programa precisa escrever em `/dev/uinput`. Opções, da mais simples:

1. **Rodar como root** (no Batocera, o serviço rodaria assim de qualquer
   forma): `sudo python -m gesture_lightgun`
2. **Regra udev + grupo input** (Linux comum):

   ```bash
   echo 'KERNEL=="uinput", GROUP="input", MODE="0660"' | \
     sudo tee /etc/udev/rules.d/99-gesture-lightgun.rules
   sudo usermod -aG input $USER   # depois relogue
   ```

   No Batocera, regras próprias vão em `/userdata/system/udev/rules.d/`.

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

1. Ligue uma webcam USB no Batocera (ou rode o programa num notebook ao
   lado, por enquanto — a saída precisa estar na mesma máquina do
   emulador nesta v0.1).
2. Instale Python + dependências (veja o README). No Batocera o sistema é
   fechado: o caminho prático é um venv em `/userdata`, sem mexer no
   sistema. **Cuidado:** se o disco do Batocera estiver com problema,
   faça backup de `/userdata` antes de qualquer experimento.
3. Teste com `--dry-run` e calibre os 4 cantos (`--calibrate`).
4. Rode sem `--dry-run` e abra um jogo de tiro. No RetroArch, confira em
   *Settings → Input* se o mouse index aponta para o nosso dispositivo e
   se o tipo de dispositivo da porta é Lightgun (cores NES/SNES/PS1 já
   fazem isso nos jogos certos).
5. Ligue o crosshair do emulador. Sem mira física, ele é seu amigo.

## Wii no Dolphin (Batocera)

Wii Remote emulado com *Motion Simulation → Point = Cursor* (posição
absoluta), B = clique esquerdo, A = clique direito. O Batocera já gera
configuração de gun para o Dolphin standalone nos jogos de tiro; com o
nosso dispositivo como pointer, a mira segue a mão.

## Problemas comuns

- **"sem permissão em /dev/uinput"** → veja a seção de permissão acima.
- **Mira invertida** → tire o espelhamento com `--no-mirror` (depende de
  onde a câmera está) e recalibre.
- **Mira tremendo** → mais luz, câmera 60 fps, aumente `deadzone` ou
  diminua `beta` no config.
- **Atraso** → feche programas pesados, use 640×480, fila já é de 1 frame.
