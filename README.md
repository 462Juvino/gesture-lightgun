# Mão na Mira 🎯📷 — Gesture Lightgun

> **EN summary:** A camera-based gesture controller for lightgun games on
> Batocera (Linux) and RetroBat (Windows) — from NES Zapper and SNES Super
> Scope to Wii shooters and arcade. Your hand is the gun: open hand to aim (never clicks by hovering),
> fist held 1s to click, fist raised to go back, pinch to shoot fast. Or hold a colorful object
> (e.g. a TV remote) and aim by its color (`--color vermelho`), flicking it up to shoot. The program presents itself to the
> system as an absolute mouse + buttons + companion keyboard, the same
> common denominator used by dedicated lightguns (Sinden, GUN4IR, AimTrak,
> OpenFIRE), so emulators that already support those mostly just work.
> This is a v0.1 prototype: fun and accessible, not arcade-perfect
> (expect roughly 60–120 ms of latency with a common webcam).

**Mão na Mira**: controle de gestos por câmera, quase em tempo real,
para jogos de tiro no **Batocera** e no
**RetroBat**: a câmera mapeia a sua mão, e o programa se apresenta para o
sistema como um **mouse absoluto + botões + teclado companheiro** — o mesmo
formato das lightguns dedicadas. É por isso que ele conversa com tantos
emuladores sem configuração especial.

## Como funciona

```
câmera → MediaPipe (mão) → mira + gestos → mouse absoluto virtual
                                              ├─ Linux: uinput/evdev
                                              └─ Windows: SendInput
```

Mesmo padrão de gestos dos jogos de câmera do Rafael — aprendeu em um,
já sabe no outro. A mira é o centro da palma, proporcional 1:1 (centro da câmera =
centro da tela, sem offset/ganho/ímã), suavizada leve com One Euro.
Calibração de 4 cantos (`--calibrate`) é opcional.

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


### 🎯 Tela inicial profissional (v0.18) — quem atira?

Ao abrir (atalho na área de trabalho, **sem janela preta de
console**), aparece a tela inicial escura com a mira: **1** escolha
quem atira, **2** clique **▶ JOGAR** (abre a câmera), **3** levante
a mão da mira pra travar e abra o **RetroBat/Batocera**. A janela de
atualização segue o mesmo visual. O **▶ JOGAR fica num rodapé fixo,
sempre visível** mesmo com a janela não maximizada ou tela pequena —
o conteúdo rola (barra/rodinha do mouse), o botão não some.
Diagnóstico com console:
`MaoNaMira.bat --console`.

**Voltar a configurar sem fechar (v0.17):** já jogando, clique no
botão **⚙ CONFIGURAR** no canto da preview (ou aperte **S** com a
preview em foco; o menu de ajuda ✋⬆ também lembra). A mira pausa,
a tela de configuração reabre, você ajusta quem atira/recarrega e
clica **▶ VOLTAR AO JOGO** — salva, aplica na hora e retoma o jogo,
sem fechar o programa nem a câmera. Fechar no X também volta ao
jogo.

### 📱 Celular pistola (v0.19) — sem câmera

Na tela inicial, em **Como você mira?**, escolha **📱 Celular
pistola** (ou rode com `--aim-mode phone`). Ao clicar **▶ JOGAR**:

1. O navegador do PC abre sozinho uma página com **QR + código da
   sala** (sala nova e descartável a cada abertura).
2. Escaneie o QR com o celular: ele abre
   `controle-celular.html?sala=CODIGO`, você toca em **Ativar
   sensor**, aponta pro **meio da TV** e toca em **Calibrar
   centro**.
3. **Mexer o celular mira** (mouse absoluto, giroscópio), **tocar
   no botão vermelho atira**, **botão azul recarrega**; tem também
   Start/Coin na tela do celular. Depois clique na janela do
   **jogo** (RetroBat/Duck Hunt) e jogue — a preview do programa
   mostra sala, conexão e onde a mira está (`q` sai, `s`
   configura, `n` gera sala nova, `c` recalibra o centro).

Como conecta, sem custo e sem conta: a página do QR (host local,
servida pelo próprio programa em `127.0.0.1`) e o celular se
encontram pela sinalização gratuita do **PeerJS** e falam direto
via **WebRTC** — funciona na **mesma rede ou pela internet**. Não
feche a página do QR enquanto joga (pode deixar atrás do jogo).
Honesto: sem servidor TURN (pago), redes muito fechadas podem não
conectar — nesse caso as páginas dizem o erro em vez de fingir.
Sensibilidade: `--phone-range 35` (graus pra atravessar a tela;
menor = mais sensível; padrão 50). É **1 jogador**; mão, mouse e
joystick continuam como sempre nos outros modos, e mouse/joystick
seguem valendo como fontes extras também no celular pistola.
**Ainda não testado em celular de verdade** — simulação e testes
automáticos cobrem sala, mira, tiro/recarga e o servidor local; o
giroscópio real é o teste do Rafael no Duck Hunt.

### 🖱🎮 Quem atira? Gesto, mouse ou joystick (v0.14)

A **mira é sempre a mão** na câmera — mas atirar/recarregar/start/coin
podem vir de outra fonte, sozinha ou combinada. Ao abrir, uma **tela
inicial simples** (botões grandes, sem PowerShell) pergunta quem faz o
quê, com presets **✋ Só gesto**, **🖱 Mão mira + mouse atira** e
**🎮 Mão mira + joystick**. Por ação dá pra ligar/desligar o gesto,
escolher o botão do mouse e **apertar o botão do joystick pra mapear**
(o programa detecta o controle: XInput no Windows, evdev no
Linux/Batocera, sem biblioteca nova). Clicou **▶ JOGAR**, salva no
`config.json` e abre a câmera; desmarque "abrir esta tela toda vez"
pra ir direto nas próximas (`--setup` reabre, `--no-setup` pula).

- **Mouse sem fio atirando:** o clique físico passa direto pro jogo,
  exatamente onde a mira da mão está — o programa não atrapalha nem
  duplica o tiro. Esquerdo atira, direito recarrega (preset mouse).
- **Joystick:** botão mapeado vira clique/tecla na mira (gatilho RT
  pra atirar fica ótimo); mapear tiro/recarga desliga o gesto daquela
  ação pra não duplicar, mas dá pra religar e usar os dois.
- Mouse também pode virar **start/coin** (clique do meio, por ex.).

**Menu (tecla M alterna jogo/menu):** mão aberta sobre o botão arma,
fechar clica; chegar já de punho fechado não faz nada, coçar desarma,
✊⬆ punho alto segurado volta (Esc). Pinça e recuo só como opção
(`--shoot-mode pinch|recoil|both`); padrão é `open`.

> **Tiro (v0.5, padrão do Pato na Mira):** ✊ punho fechado mira,
> ✋ abriu atira. Pinça fora do padrão (mão abaixada parecia pinça e
> atirava sozinha); recuo/pinça só com `--shoot-mode recoil|pinch|both`.
>
> **Menu x jogo:** tecla **M** alterna. No menu, mão aberta sobre o
> botão arma e fechar clica (chegar fechado não faz nada, coçar
> desarma, punho alto volta). No jogo, fechar é mirar e abrir é atirar.
> 🙏 mãos abertas juntas no peito seguradas pausam; recarga é outra mão encostando no punho que mira, toque breve — não confunde.
>
> **Ajuda (v0.10):** levante a mão da mira **aberta pra cima** (nem
> precisa levantar muito) e segure **0,7s** — anel grande na preview
> mostra o progresso e a dica fica no rodapé. Abre o **menu de
> gestos** (mirar, atirar, recarregar, pausa, **👍 joinha 0,5s =
> Start**, **👎 polegar pra baixo 0,5s = Coin**, menu, voltar,
> teclas). Repetir o gesto fecha. Mão que já está aberta subindo
> conta; abrir a partir do punho **já lá em cima** continua sendo
> **tiro**, não ajuda. A preview mostra grande **PUNHO = MIRA** /
> **ABRIU = TIRO** pra aprender o gesto.

### 🔒 Mão principal travada (v0.7)

Na abertura aparece **"LEVANTE A MÃO DA MIRA E SEGURE"**: levante a mão
que vai mirar e segure um instante — ela fica **travada** como mão
principal (identidade por lado direito/esquerdo + posição +
continuidade do movimento). A partir daí:

- **Mira e menu são só dela**: ✊ punho mira, ✋ abriu atira; no menu,
  aberta arma e fechar clica — sempre a mão travada, mesmo cruzando
  as mãos ou com a outra colada na mira.
- **A outra mão só recarrega e pausa**: encostar no punho recarrega,
  🙏 as duas abertas juntas no peito pausam. Ela nunca rouba a mira.
- **Se a mão da mira some**, a mira para e espera: a outra mão sozinha
  não mira, não atira e não clica. Quando a **mesma** mão reaparece
  (mesmo em outro lugar do quadro), a mira retoma dela.
- Na preview, a mão da mira aparece verde com o rótulo
  **MAO DA MIRA DIREITA/ESQUERDA** e a outra em laranja
  ("outra (recarga/pausa)"). O lado é o **seu**: com a câmera
  espelhada (padrão), sua mão direita é DIREITA (o rótulo cru do
  MediaPipe vem invertido e o programa corrige — v0.9).

Escolher/trocar a mão:

```bash
# Fixar o lado desde a abertura (só aquela mão trava)
python -m gesture_lightgun --main-hand direita   # ou esquerda
# No config.json:  "main_hand": "direita"  (auto|direita|esquerda)
```

Sem fixar (`auto`, padrão), trava a mão que você levantar; se as duas
subirem juntas na mesma altura, ele espera uma se destacar. Para
**trocar na hora**, aperte **h** na janela de preview e levante a
outra mão — recalibra sem fechar o programa.

### 🎯🎯 2 jogadores (`--players 2`)

Na tela inicial ("Quantos jogadores?"), no config (`"players": 2`) ou
na CLI (`--players 2`). O padrão continua **1 jogador**, igual a
sempre. Em 2 jogadores, a calibração é **em sequência, um de cada
vez**:

1. **P1** (lado **esquerdo** da preview, mão **verde**) levanta a mão
   e segura um instante — trava. `--main-hand` fixa a mão do P1.
2. **P2** (lado **direito**, mão **ciano**) faz o mesmo — trava.
3. Jogando: cada um mira com a sua mão travada (✊ mira, ✋ abriu
   atira, com faísca na mira da preview). **Cada um no seu lado**:
   a identidade é lado da mão + continuidade do movimento — cruzar
   as mãos devagar, ou uma sumir atrás da outra, **pode trocar os
   jogadores** (principalmente se os dois jogam com a mesma mão,
   ex.: os dois com a direita). Tecla **h** recalibra os dois.

> **Limite honesto — leia antes de esperar 2 guns:** o **P1 mira no
> mouse** como sempre. O **P2 mira desenhada na preview** (mira ciano)
> e **atira por tecla** configurável (`--p2-shoot-key`, padrão `x`;
> recarga `z`, Start `2`, Coin `6` — mapeie no emulador como os
> botões do jogador 2). Emulador com **2 guns de verdade exige um 2º
> dispositivo** (segundo mouse absoluto/HID): **este modo não cria a
> 2ª gun**, então a mira do P2 não entra no jogo como gun separada.
> Serve p/ jogos que aceitam P2 por teclado e p/ treinar/testar a
> identidade das duas mãos; 2 guns reais continuam no roadmap
> (uinput ×2 no Linux, HID virtual no Windows).

A câmera lê **2 mãos no total**: em 2P cada jogador usa **uma** mão,
então recarga encostando a outra mão no punho e pausa 🙏 são **só do
1P** (em 2P, recarga por gesto é `--reload-mode down`, mão aberta
descendo; mouse/joystick da tela inicial continuam valendo p/ o P1).
Mira por objeto colorido também é só 1P. A calibração de cantos é a
mesma p/ os dois (mesma câmera/TV).

### 🎨 Mira por objeto colorido (v0.4)

Segurar um objeto de cor viva na mão — controle da TV, brinquedo,
garrafinha — costuma mirar **mais firme que o dedo**: a câmera acha o
maior bloco da cor escolhida e o centro dele vira a mira. O **flick do
objeto pra cima atira** (mesmo recuo da mão-arma), e pinça/punho/
punho alto continuam valendo quando a mão é lida.

```bash
# Diga a cor do objeto (vermelho, laranja, amarelo, verde, azul, rosa)
python -m gesture_lightgun --dry-run --color vermelho

# Cor fora da lista ou luz difícil? Calibre com o objeto de verdade:
# segure no CENTRO da câmera (caixa na preview) e aperte ESPAÇO.
# A cor amostrada é salva no config.json e o modo color liga sozinho.
python -m gesture_lightgun --dry-run --calibrate-color

# Depois é só rodar normal (a cor salva é usada)
python -m gesture_lightgun --config config.json
```

Na preview, a máscara da cor aparece translúcida sobre o objeto, com
contorno e centro marcados — dá pra ver na hora se está pegando o
objeto ou o fundo. Tecla **o** recalibra a cor a qualquer momento.

Dicas pra funcionar bem:

- Objeto de **cor viva e fosca** (sem brilho espelhado), do tamanho
  da mão ou maior.
- Evite cor parecida com a **roupa, parede ou sofá** atrás de você —
  se o fundo tiver a mesma cor, a mira pula pra lá.
- **Luz boa** no objeto; no escuro a cor apaga e some da máscara.
- Se pegar o fundo: diminua `--color-tolerance` (padrão 12) ou
  aumente `--color-min-area`. Se perder o objeto: aumente a
  tolerância ou recalibre a cor na luz do ambiente.
- A calibração dos 4 cantos (`c` / `--calibrate`) funciona igual,
  apontando com o objeto.

> **Duck Hunt no RetroBat não atira / sem mira? (v0.12)** O Mão na
> Mira é mouse do sistema (SendInput): no RetroArch use **Settings →
> Drivers → Input = `dinput`** (o `raw` ignora mouse injetado),
> **Enable Gun + Crosshair ON** nas opções do jogo, core **FCEUmm**
> com **Zapper na porta 2** e `Show Crosshair` ligado. Clique segura
> 80ms, preview abre pequena no canto mostrando `FOCO:` — clique na
> janela do jogo antes de atirar. Passo exato em
> [docs/retrobat.md](docs/retrobat.md).

## Instalação

Requer Python 3.10+.

```bash
git clone https://github.com/462Juvino/gesture-lightgun.git
cd gesture-lightgun
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux: source .venv/bin/activate
pip install -r requirements.txt
```

No Linux, a saída virtual usa `python-evdev` (já está no
`requirements.txt` com marcador de plataforma) e precisa de permissão em
`/dev/uinput` — veja [docs/batocera.md](docs/batocera.md).

O modelo da mão (MediaPipe Tasks) **baixa sozinho na primeira vez**,
com progresso, para o cache do usuário
(Windows: `%LOCALAPPDATA%\MaoNaMira`, Linux: `~/.cache/mao-na-mira`).
Sem internet ele avisa claro e tenta de novo ao abrir.

## Uso

```bash
# Teste seguro primeiro: só imprime os eventos, não controla nada
python -m gesture_lightgun --dry-run

# Calibrar os 4 cantos da TV (aponte e aperte ESPAÇO em cada canto)
python -m gesture_lightgun --calibrate

# Jogar (saída automática: uinput no Linux, SendInput no Windows)
python -m gesture_lightgun

# Opções úteis
python -m gesture_lightgun --camera 1 --fps 60 --context menu
python -m gesture_lightgun --config config.json
python -m gesture_lightgun --color verde        # mira pelo objeto
python -m gesture_lightgun --calibrate-color    # amostrar a cor real
python -m gesture_lightgun --main-hand direita  # mão da mira fixa
python -m gesture_lightgun --players 2          # 2 jogadores (P2 preview+tecla)
python -m gesture_lightgun --players 2 --p2-shoot-key k  # tecla do tiro do P2
```

Ao abrir, levante a mão da mira e segure um instante p/ travar (ver
"Mão principal travada"). Na janela de preview: **q** sai, **m**
jogo/menu, **h** troca/recalibra a mão da mira, **c** recalibra os
cantos, **o** calibra a cor do objeto, **1** start, **5** coin.
A calibração fica salva em `calibration.json`.

Dicas de enquadramento: câmera perto da TV, apontada para você, boa luz no
rosto/mão, e calibre com a mão na altura que você vai jogar. Mira visível
(crosshair) ligada no emulador ajuda muito — sem linha de mira física, o
erro é de centímetros.

## Compatibilidade (resumo)

| Sistema | Como a mira entra | Observação |
|---|---|---|
| NES Zapper (Duck Hunt) | Lightgun libretro | 1 jogador |
| SNES Super Scope / Justifier | Lightgun libretro | 1 jogador |
| Master System / Mega Drive / Saturn | Lightgun libretro | Saturn até 4* |
| PS1 GunCon (DuckStation/cores) | Pointer absoluto | 2 jogadores* |
| PS2 GunCon2 (PCSX2) | Pointer absoluto | 1 jogador garantido |
| Dreamcast/NAOMI (Flycast) | Light Gun por porta | 2 jogadores* |
| Arcade MAME/FBNeo/Model 2/3 | Lightgun/multimouse | até 4* |
| Arcade PC (TeknoParrot, Windows) | RawInput absoluto | exige HID real* |
| Wii shooters (Dolphin emulado) | Ponteiro = cursor absoluto | 1 mira por cursor |

\* Multi-jogador de verdade exige um dispositivo separado por jogador. O
modo `--players 2` trava as duas mãos (P1 mouse, P2 preview + tecla),
mas **não** cria esse 2º dispositivo: como gun, continuamos **1
jogador** — no Linux via uinput (já é um dispositivo de verdade, o
caminho para multi está aberto) e no Windows via SendInput (cursor
único, sem identidade RawInput — TeknoParrot/DemulShooter multi não
enxergam). Detalhes em [docs/batocera.md](docs/batocera.md) e
[docs/retrobat.md](docs/retrobat.md).

## Limites honestos

- **Latência:** lightgun dedicada responde em poucos ms; câmera comum
  (30 fps) + MediaPipe fica em **60–120 ms** do movimento ao cursor.
  Com câmera 60 fps, boa luz e exposição curta, dá para mirar ~40–70 ms.
  Jogável e divertido; não é arcade-perfect.
- **Precisão:** você aponta a mão no ar, sem mira física. Crosshair
  visível é praticamente obrigatório.
- **Recarregar fora da tela** é o gesto mais frágil (a mão sai do
  enquadramento) — por isso a recarga principal é encostar a outra mão no punho que mira (`--reload-mode hands`, padrão; `down` = swipe, `off` desliga).
- **Detecção automática** como "arma" nos frontends depende de entrar nas
  listas curadas do Batocera/RetroBat; até lá funcionamos como mouse
  absoluto genérico (1 jogador ótimo, multi manual).
- Não usamos VID/PID nem assets de outras marcas, e não incluímos ROMs.

## Testes

```bash
python -m unittest discover -s tests -v   # ou: pytest
```

Cobrem suavização, calibração, a máquina de gestos com landmarks
sintéticos (incl. histerese abrir/fechar), a trava da mão principal
(cruzar as mãos, mão da mira sumir, outra mão colada na mira,
recalibrar/trocar), o modo 2 jogadores (calibração P1→P2, identidade
cruzando com lados iguais/diferentes, uma mão nunca é dos dois) e a
mira por objeto colorido com frames sintéticos (sem câmera). Câmera
real com duas pessoas, Batocera e RetroBat reais ainda precisam de
teste no hardware — relatos são bem-vindos nas issues.

## Roadmap

1. **v0.1:** 1 jogador, pinça/swipe, uinput + SendInput.
   **v0.2:** padrão dos jogos de câmera — ✋ mira, ✊ 1s clique, ✊⬆ voltar.
   **v0.3:** 👉 mão-arma mira, 🔫 recuo atira.
   **v0.4:** 🎨 mira por objeto colorido + calibração de cor.
   **v0.5:** ✊ punho mira 1:1, ✋ abriu atira, menu armar-e-fechar, 🙏 pausa.
   **v0.6:** recarga encostando a outra mão no punho (`--reload-mode hands|down|off`).
   **v0.7:** mão principal travada — levante a mão da mira na abertura
   (`--main-hand auto|direita|esquerda`, tecla **h** troca); outra mão só
   recarrega/pausa, nunca rouba mira/menu; sumiu, espera a mesma voltar.
   **v0.8:** instalação leigo — modelo baixa sozinho, `MaoNaMira.bat`
   dois cliques.
   **v0.9:** lado corrigido no espelho (sua direita = DIREITA),
   ✋⬆ mão aberta alta abre/fecha o menu de gestos na preview,
   log "mão voltou" só em transição real (debounce, sem spam).
   **v0.10:** ajuda mais fácil (aberta pra cima 0,7s, limiar
   baixo, anel grande, dica no rodapé, aberta subindo conta),
   👍 joinha 0,5s = Start e 👎 polegar pra baixo 0,5s = Coin,
   preview grande PUNHO = MIRA / ABRIU = TIRO.
   **v0.11:** primeira abertura cria o atalho "Mão na Mira"
   (ícone próprio) na área de trabalho — depois é só dois cliques
   nele, sem PowerShell/terminal (Windows e Linux).
   **v0.12:** Duck Hunt/RetroBat — clique segura 80ms, preview
   pequena no canto com `FOCO:`, guia `dinput` + Zapper porta 2.
   **v0.13:** atualização automática — ao abrir checa o
   GitHub e, se houver versão nova, mostra janela simples
   **"Atualizar agora / Depois"**; atualizar baixa, instala e
   reinicia sozinho, sem PowerShell. Versão visível no console e
   na preview. Sem internet abre normal. `--no-update-check`
   desliga a checagem, `--version` mostra a versão.
   **v0.14:** tela inicial quem atira (gesto/mouse/joystick).
   **v0.15:** interface gamer escura (tela inicial +
   atualização, mira desenhada, botões grandes, fluxo 3 passos),
   abre sem console preto (`--console` p/ diagnóstico).
   **v0.16:** ▶ JOGAR em rodapé fixo sempre visível,
   conteúdo rolável, janela cabe na tela (não maximizada ok).
   **v0.18:** interface profissional desenhada em canvas — gradiente, cards arredondados com sombra, botões pill, toggles, presets visuais e chips; atualização no mesmo visual.
   **v0.19 (esta):** 📱 celular pistola — opção na tela inicial
   (Como você mira?): QR/código da sala no navegador, celular
   conecta via PeerJS/WebRTC grátis (sem Firebase), giroscópio
   mira o mouse absoluto, toque atira, botão recarrega,
   Start/Coin na tela; mesma rede ou internet, 1 jogador,
   mão/mouse/joystick intactos. Não testado em hardware ainda.
   **v0.17:** voltar a configurar sem fechar — botão
   ⚙ CONFIGURAR na preview / tecla S reabre a tela com a mira
   pausada; ▶ VOLTAR AO JOGO salva e retoma.
2. Reload offscreen opcional e mira por dois objetos (2 jogadores).
   (Feito: `--players 2` com as duas mãos travadas — P1 mouse, P2
   preview + tecla; **não** é a 2ª gun.)
3. Dois jogadores de verdade no Linux (uinput ×2, um dispositivo por
   jogador) e pedido de inclusão na lista de lightguns do Batocera.
4. Servidor DSU (movimento/giroscópio de gestos para Wii/Switch/3DS).
5. Windows multi-jogador com HID virtual de verdade + lista do RetroBat.
6. Agente de rede (câmera no celular/TV, emulador em outro PC).

## Licença

MIT — veja [LICENSE](LICENSE).

## Instalação fácil (leigo) — 3 passos

1. Baixe o projeto (Code → Download ZIP no GitHub) e extraia.
2. **Windows:** dois cliques em **`MaoNaMira.bat`** — ele acha o Python
   (mesmo fora do PATH), instala tudo na primeira vez, cria o atalho
   **"Mão na Mira"** (ícone próprio) na **área de trabalho** e abre o
   programa. Sem PowerShell, sem digitar comando. (Precisa do Python
   instalado: python.org, marcando "Add python.exe to PATH" ajuda, mas
   não é obrigatório.) **Linux:** `./installer/instalar-linux.sh`.
3. Levante a mão da mira e segure — o modelo baixa sozinho na
   primeira vez. Pronto. **Das próximas vezes, é só dois cliques no
   atalho "Mão na Mira" da área de trabalho.** Se sair versão nova,
   ao abrir aparece **"Atualização disponível — Atualizar agora /
   Depois"**: um clique e ele atualiza e reinicia sozinho.
- **Linux:** `./installer/instalar-linux.sh` cria venv + atalho
  "Mão na Mira" na área de trabalho e no menu de aplicativos.
  **Batocera:** mesmo script num venv em `/userdata`
  (backup antes se o disco estiver ruim — ver docs/batocera.md).
- **Calibração guiada:** `--calibrate` mostra "CALIBRA 1/4": punho
  fechado no canto indicado, **abra a mão** e ele captura sozinho.
  Sem calibrar, a mira já é 1:1 proporcional.

Latência: fila de 1 frame, modelo leve, One Euro adaptativo com
previsão de ~1 frame. Simulação do filtro: 90% de um degrau em ~83 ms
(v0.4: ~300 ms) — sem câmera/modelo; no hardware real, some o tempo
da webcam + MediaPipe (tipicamente 60–120 ms no total).
