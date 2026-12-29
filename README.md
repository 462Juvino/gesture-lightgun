# Gesture Lightgun 🎯📷

> **EN summary:** A camera-based gesture controller for lightgun games on
> Batocera (Linux) and RetroBat (Windows) — from NES Zapper and SNES Super
> Scope to Wii shooters and arcade. Your hand is the gun: point to aim,
> pinch to shoot, swipe down to reload. The program presents itself to the
> system as an absolute mouse + buttons + companion keyboard, the same
> common denominator used by dedicated lightguns (Sinden, GUN4IR, AimTrak,
> OpenFIRE), so emulators that already support those mostly just work.
> This is a v0.1 prototype: fun and accessible, not arcade-perfect
> (expect roughly 60–120 ms of latency with a common webcam).

Controle de gestos por câmera para jogos de tiro no **Batocera** e no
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

- **Mira:** ponta do indicador (ou centro da palma), mapeada por
  calibração de 4 cantos, suavizada com filtro One Euro.
- **Atirar:** pinça polegar+indicador 🤏 (clique esquerdo).
- **Recarregar:** mão aberta descendo rápido ✋⬇ (clique direito).
- **Pausar:** punho fechado segurado ✊ (tecla Esc, configurável).
- **Start:** "joinha" segurado 👍 (tecla 1) · **Coin:** sinal de "V"
  segurado ✌ (tecla 5). Teclas 1/5 na janela de preview também funcionam.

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

Se a sua versão do MediaPipe for a nova (API Tasks), baixe o modelo da mão
e coloque na pasta do programa:

```bash
curl -L -o hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
```

(Versões clássicas do MediaPipe com `solutions.hands` não precisam disso.)

## Uso

```bash
# Teste seguro primeiro: só imprime os eventos, não controla nada
python -m gesture_lightgun --dry-run

# Calibrar os 4 cantos da TV (aponte e aperte ESPAÇO em cada canto)
python -m gesture_lightgun --calibrate

# Jogar (saída automática: uinput no Linux, SendInput no Windows)
python -m gesture_lightgun

# Opções úteis
python -m gesture_lightgun --camera 1 --fps 60 --aim palm
python -m gesture_lightgun --config config.json
```

Na janela de preview: **q** sai, **c** recalibra, **1** start, **5** coin.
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

\* Multi-jogador de verdade exige um dispositivo separado por jogador. Nesta
v0.1 somos **1 jogador**: no Linux via uinput (já é um dispositivo de
verdade, o caminho para multi está aberto) e no Windows via SendInput
(cursor único, sem identidade RawInput — TeknoParrot/DemulShooter multi
não enxergam). Detalhes em [docs/batocera.md](docs/batocera.md) e
[docs/retrobat.md](docs/retrobat.md).

## Limites honestos

- **Latência:** lightgun dedicada responde em poucos ms; câmera comum
  (30 fps) + MediaPipe fica em **60–120 ms** do movimento ao cursor.
  Com câmera 60 fps, boa luz e exposição curta, dá para mirar ~40–70 ms.
  Jogável e divertido; não é arcade-perfect.
- **Precisão:** você aponta a mão no ar, sem mira física. Crosshair
  visível é praticamente obrigatório.
- **Recarregar fora da tela** é o gesto mais frágil (a mão sai do
  enquadramento) — por isso o reload principal é o swipe para baixo.
- **Detecção automática** como "arma" nos frontends depende de entrar nas
  listas curadas do Batocera/RetroBat; até lá funcionamos como mouse
  absoluto genérico (1 jogador ótimo, multi manual).
- Não usamos VID/PID nem assets de outras marcas, e não incluímos ROMs.

## Testes

```bash
python -m unittest discover -s tests -v   # ou: pytest
```

Cobrem suavização, calibração e a máquina de gestos com landmarks
sintéticos (sem câmera). Câmera real, Batocera e RetroBat reais ainda
precisam de teste no hardware — relatos são bem-vindos nas issues.

## Roadmap

1. **v0.1 (esta):** 1 jogador, pinça/swipe/punho, uinput + SendInput.
2. Gesto de tiro ainda mais robusto e reload offscreen opcional.
3. Dois jogadores no Linux (uinput ×2, identidade por posição na câmera)
   e pedido de inclusão na lista de lightguns do Batocera.
4. Servidor DSU (movimento/giroscópio de gestos para Wii/Switch/3DS).
5. Windows multi-jogador com HID virtual de verdade + lista do RetroBat.
6. Agente de rede (câmera no celular/TV, emulador em outro PC).

## Licença

MIT — veja [LICENSE](LICENSE).
