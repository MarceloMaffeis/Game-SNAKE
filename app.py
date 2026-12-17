import os
# Configura o Pygame para rodar em servidores web (Streamlit Cloud) sem exigir monitor físico
os.environ["SDL_VIDEODRIVER"] = "dummy"

import json
import random
from datetime import datetime
import numpy as np
import pandas as pd
import pygame
import streamlit as st
import streamlit.components.v1 as components

# Inicialização dos módulos matemáticos e de colisão do Pygame
pygame.init()

# =====================================================================
# CONFIGURAÇÃO DA PÁGINA (STREAMLIT)
# =====================================================================
st.set_page_config(
    page_title="Labirinto das Cobrinhas 3D",
    page_icon="🐍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =====================================================================
# 1. MEMÓRIA & ARMAZENAMENTO (SESSION STATE + PANDAS + NUMPY)
# =====================================================================
def inicializar_memoria():
    """Inicializa as estruturas de dados em memória e armazenamento de histórico."""
    if "historico_partidas" not in st.session_state:
        st.session_state.historico_partidas = pd.DataFrame(
            columns=["Partida", "Data/Hora", "Pontuação", "Tamanho Final", "Cor Utilizada"]
        )
    if "jogo_id" not in st.session_state:
        st.session_state.jogo_id = 1
    if "ultimo_placar" not in st.session_state:
        st.session_state.ultimo_placar = 0
    if "dificuldade" not in st.session_state:
        st.session_state.dificuldade = "Médio (Labirinto Clássico)"

inicializar_memoria()

def gerar_matriz_labirinto(tamanho: int = 18, nivel: str = "Médio (Labirinto Clássico)") -> np.ndarray:
    """
    Gera a matriz 2D/3D do labirinto utilizando NumPy e valida colisões com Pygame.Rect.
    0 = Caminho livre | 1 = Parede elevada 3D
    """
    grid = np.zeros((tamanho, tamanho), dtype=int)

    # Bordas externas do labirinto com aberturas estratégicas (túneis)
    grid[0, :] = 1
    grid[-1, :] = 1
    grid[:, 0] = 1
    grid[:, -1] = 1

    # Aberturas de teletransporte nas laterais
    meio = tamanho // 2
    grid[meio, 0] = 0
    grid[meio, -1] = 0

    if "Fácil" in nivel:
        # Poucos obstáculos internos
        obstaculos = [(4, 4), (4, 5), (13, 12), (13, 13)]
    elif "Difícil" in nivel:
        # Labirinto denso
        obstaculos = [
            (3, 3), (3, 4), (3, 5), (4, 3),
            (3, 12), (3, 13), (3, 14), (4, 14),
            (13, 3), (14, 3), (14, 4), (14, 5),
            (13, 14), (14, 12), (14, 13), (14, 14),
            (7, 7), (7, 10), (10, 7), (10, 10),
            (8, 5), (9, 5), (8, 12), (9, 12)
        ]
    else:
        # Nível Médio: Barreiras simétricas
        obstaculos = [
            (4, 4), (4, 5), (5, 4),
            (4, 12), (4, 13), (5, 13),
            (12, 4), (13, 4), (13, 5),
            (12, 13), (13, 12), (13, 13),
            (8, 8), (8, 9), (9, 8), (9, 9)
        ]

    # Validação geométrica usando Pygame Rect para garantir área segura de spawn no centro-esquerda
    zona_segura = pygame.Rect(2, 8, 6, 3)
    for r, c in obstaculos:
        if 0 <= r < tamanho and 0 <= c < tamanho:
            if not zona_segura.collidepoint(c, r):
                grid[r, c] = 1

    return grid

def definir_paleta_cores_pygame() -> list:
    """Usa pygame.Color para calcular variações de luz e sombra 3D para a cobrinha."""
    nomes = [
        ("Verde Esmeralda", "#10b981"),
        ("Azul Cobalto", "#3b82f6"),
        ("Roxo Neon", "#a855f7"),
        ("Laranja Solar", "#f97316"),
        ("Rosa Magenta", "#ec4899"),
        ("Ciano Elétrico", "#06b6d4"),
    ]
    paleta = []
    for nome, hex_cor in nomes:
        cor_base = pygame.Color(hex_cor)
        # Gera tons mais claros (topo 3D) e mais escuros (lateral 3D)
        topo = cor_base.lerp(pygame.Color("#ffffff"), 0.25)
        lateral = cor_base.lerp(pygame.Color("#000000"), 0.30)
        paleta.append({
            "nome": nome,
            "base": f"rgb({cor_base.r},{cor_base.g},{cor_base.b})",
            "topo": f"rgb({topo.r},{topo.g},{topo.b})",
            "lateral": f"rgb({lateral.r},{lateral.g},{lateral.b})"
        })
    return paleta

# =====================================================================
# BARRA LATERAL: ARQUITETURA DO SISTEMA & CONTROLES
# =====================================================================
with st.sidebar:
    st.title("🐍 Labirinto 3D")
    st.markdown("### Arquitetura do Sistema")
    st.info(
        "**Entradas:** Setas (Mover) | **A** (Cor) | **B** (Reiniciar)\n\n"
        "**Processos:** Engine 3D + Colisões (`Pygame`)\n\n"
        "**Memória:** Matriz espacial (`NumPy`)\n\n"
        "**Armazenamento:** Ranking (`Pandas`)\n\n"
        "**Saída:** Placar, Frutas 3D e Fim de Jogo"
    )

    st.divider()
    nivel_escolhido = st.selectbox(
        "Complexidade do Labirinto:",
        ["Fácil (Campo Aberto)", "Médio (Labirinto Clássico)", "Difícil (Labirinto Fechado)"],
        index=1
    )

    velocidade_ms = st.slider(
        "Velocidade da Cobrinha (ms por passo):",
        min_value=70,
        max_value=220,
        value=125,
        step=15,
        help="Valores menores deixam a cobrinha mais rápida."
    )

    if st.button("🔄 Gerar Novo Labirinto / Reiniciar", use_container_width=True):
        st.session_state.jogo_id += 1
        st.rerun()

# =====================================================================
# PROCESSAMENTO DE DADOS PARA O MOTOR 3D
# =====================================================================
matriz_labirinto = gerar_matriz_labirinto(tamanho=18, nivel=nivel_escolhido)
paleta_cores = definir_paleta_cores_pygame()

# Converte a matriz NumPy para Pandas DataFrame (inspecionável) e JSON para o canvas 3D
df_mapa = pd.DataFrame(matriz_labirinto)
mapa_json = json.dumps(matriz_labirinto.tolist())
cores_json = json.dumps(paleta_cores)

# =====================================================================
# 2. SAÍDA PRINCIPAL: ARENA 3D INTERATIVA (ENTRADAS + PROCESSO + SAÍDA)
# =====================================================================
st.markdown("## 🎮 Arena 3D - Labirinto das Cobrinhas")
st.caption("Clique sobre a área do jogo abaixo para ativar o teclado: **Setas Direcionais** movem | **A** troca a cor | **B** reinicia.")

html_jogo_3d = f"""
<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; }}
  body {{
    background: #0f172a;
    color: #f8fafc;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 12px;
    overflow: hidden;
  }}
  .hud-bar {{
    width: 100%;
    max-width: 820px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #1e293b;
    border: 1px solid #334155;
    border-radius: 12px;
    padding: 10px 18px;
    margin-bottom: 10px;
    box-shadow: 0 4px 15px rgba(0,0,0,0.4);
  }}
  .hud-item {{ display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; }}
  .badge {{
    background: #0f172a;
    padding: 4px 12px;
    border-radius: 8px;
    border: 1px solid #475569;
    color: #38bdf8;
    font-size: 16px;
  }}
  .canvas-wrapper {{
    position: relative;
    border-radius: 14px;
    overflow: hidden;
    box-shadow: 0 12px 35px rgba(0,0,0,0.65);
    border: 2px solid #334155;
    background: radial-gradient(circle at center, #1e293b 0%, #090d16 100%);
  }}
  canvas {{ display: block; outline: none; }}
  #game-over-overlay {{
    position: absolute;
    inset: 0;
    background: rgba(9, 13, 22, 0.86);
    backdrop-filter: blur(5px);
    display: none;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    text-align: center;
    z-index: 10;
    padding: 20px;
  }}
  #game-over-overlay h1 {{
    font-size: 42px;
    color: #ef4444;
    text-shadow: 0 0 20px rgba(239, 68, 68, 0.6);
    margin-bottom: 8px;
    letter-spacing: 2px;
  }}
  #game-over-overlay p {{ font-size: 18px; color: #cbd5e1; margin-bottom: 6px; }}
  .btn-restart {{
    margin-top: 18px;
    padding: 12px 28px;
    font-size: 17px;
    font-weight: bold;
    color: #ffffff;
    background: linear-gradient(135deg, #10b981, #059669);
    border: none;
    border-radius: 10px;
    cursor: pointer;
    box-shadow: 0 4px 15px rgba(16, 185, 129, 0.4);
    transition: transform 0.15s ease, box-shadow 0.15s ease;
  }}
  .btn-restart:hover {{ transform: scale(1.05); box-shadow: 0 6px 20px rgba(16, 185, 129, 0.6); }}
  .controls-hint {{
    margin-top: 10px;
    font-size: 13px;
    color: #94a3b8;
    display: flex;
    gap: 18px;
    flex-wrap: wrap;
    justify-content: center;
  }}
  kbd {{
    background: #334155;
    border-radius: 4px;
    padding: 2px 6px;
    color: #f8fafc;
    font-weight: bold;
    border: 1px solid #475569;
  }}
</style>
</head>
<body>

<div class="hud-bar">
  <div class="hud-item">🏆 Placar: <span id="score-val" class="badge">0</span></div>
  <div class="hud-item">🍎 Fruta Atual: <span id="fruit-name" class="badge">Maçã</span></div>
  <div class="hud-item">🎨 Cor: <span id="color-name" class="badge">Verde Esmeralda</span></div>
  <div class="hud-item">🥇 Recorde Sessão: <span id="best-val" class="badge">0</span></div>
</div>

<div class="canvas-wrapper">
  <canvas id="gameCanvas" width="820" height="540" tabindex="0"></canvas>
  <div id="game-over-overlay">
    <h1>FIM DE JOGO!</h1>
    <p id="death-reason">A cobrinha colidiu!</p>
    <p>Pontuação Final: <strong id="final-score" style="color:#38bdf8; font-size:24px;">0</strong> pontos</p>
    <button class="btn-restart" onclick="reiniciarJogo()">🔄 Reiniciar Jogo (ou pressione B)</button>
  </div>
</div>

<div class="controls-hint">
  <span><kbd>⬆️</kbd> <kbd>⬇️</kbd> <kbd>⬅️</kbd> <kbd>➡️</kbd> Mover Cobrinha</span>
  <span><kbd>A</kbd> Trocar Cor da Cobrinha</span>
  <span><kbd>B</kbd> Reiniciar Partida</span>
</div>

<script>
const MAPA = {mapa_json};
const PALETA = {cores_json};
const VELOCIDADE_MS = {velocidade_ms};
const GRID_SIZE = MAPA.length;

const canvas = document.getElementById("gameCanvas");
const ctx = canvas.getContext("2d");

// Frutas variadas (cada uma vale 1 ponto)
const FRUTAS_VARIADAS = [
  {{ nome: "Maçã", emoji: "🍎", cor: "#ef4444", brilho: "#fca5a5" }},
  {{ nome: "Banana", emoji: "🍌", cor: "#eab308", brilho: "#fef08a" }},
  {{ nome: "Uva", emoji: "🍇", cor: "#8b5cf6", brilho: "#ddd6fe" }},
  {{ nome: "Melancia", emoji: "🍉", cor: "#22c55e", brilho: "#bbf7d0" }},
  {{ nome: "Morango", emoji: "🍓", cor: "#f43f5e", brilho: "#fecdd3" }},
  {{ nome: "Laranja", emoji: "🍊", cor: "#f97316", brilho: "#fed7aa" }},
  {{ nome: "Cereja", emoji: "🍒", cor: "#dc2626", brilho: "#fecaca" }},
  {{ nome: "Abacaxi", emoji: "🍍", cor: "#facc15", brilho: "#fef9c3" }}
];

// Estado do Jogo (Memória local em tempo real)
let snake = [];
let dir = {{ x: 1, y: 0 }};
let nextDir = {{ x: 1, y: 0 }};
let food = null;
let score = 0;
let bestScore = parseInt(localStorage.getItem("snake3d_best") || "0");
let colorIndex = 0;
let gameOver = false;
let lastStepTime = 0;
let pulsePhase = 0;

document.getElementById("best-val").innerText = bestScore;

// Parâmetros de Projeção Isométrica 3D
const TILE_W = 38;
const TILE_H = 19;
const ORIGIN_X = canvas.width / 2;
const ORIGIN_Y = 95;

function isoToScreen(gx, gy, gz = 0) {{
  const sx = ORIGIN_X + (gx - gy) * (TILE_W / 2);
  const sy = ORIGIN_Y + (gx + gy) * (TILE_H / 2) - gz;
  return {{ x: sx, y: sy }};
}}

function spawnFruta() {{
  let livres = [];
  for (let r = 0; r < GRID_SIZE; r++) {{
    for (let c = 0; c < GRID_SIZE; c++) {{
      if (MAPA[r][c] === 0 && !snake.some(s => s.x === c && s.y === r)) {{
        livres.push({{ x: c, y: r }});
      }}
    }}
  }}
  if (livres.length > 0) {{
    const pos = livres[Math.floor(Math.random() * livres.length)];
    const tipo = FRUTAS_VARIADAS[Math.floor(Math.random() * FRUTAS_VARIADAS.length)];
    food = {{ x: pos.x, y: pos.y, tipo: tipo }};
    document.getElementById("fruit-name").innerText = tipo.emoji + " " + tipo.nome;
  }}
}}

function reiniciarJogo() {{
  snake = [
    {{ x: 5, y: 9 }},
    {{ x: 4, y: 9 }},
    {{ x: 3, y: 9 }}
  ];
  dir = {{ x: 1, y: 0 }};
  nextDir = {{ x: 1, y: 0 }};
  score = 0;
  gameOver = false;
  document.getElementById("score-val").innerText = "0";
  document.getElementById("game-over-overlay").style.display = "none";
  atualizarHUDCor();
  spawnFruta();
  canvas.focus();
}}

function trocarCorCobrinha() {{
  colorIndex = (colorIndex + 1) % PALETA.length;
  atualizarHUDCor();
}}

function atualizarHUDCor() {{
  const corAtual = PALETA[colorIndex];
  const badge = document.getElementById("color-name");
  badge.innerText = corAtual.nome;
  badge.style.color = corAtual.topo;
}}

// =====================================================================
// ENTRADAS DE TECLADO (SETAS, "A" e "B")
// =====================================================================
window.addEventListener("keydown", (e) => {{
  const key = e.key;

  // Bloqueia rolagem da página ao usar setas
  if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", " "].includes(key)) {{
    e.preventDefault();
  }}

  // Tecla "A" -> Trocar cor da cobrinha
  if (key === "a" || key === "A") {{
    trocarCorCobrinha();
    return;
  }}

  // Tecla "B" -> Reiniciar o jogo
  if (key === "b" || key === "B") {{
    reiniciarJogo();
    return;
  }}

  if (gameOver) return;

  // Setas direcionais do teclado (impede reversão de 180 graus)
  if (key === "ArrowUp" && dir.y !== 1) {{
    nextDir = {{ x: 0, y: -1 }};
  }} else if (key === "ArrowDown" && dir.y !== -1) {{
    nextDir = {{ x: 0, y: 1 }};
  }} else if (key === "ArrowLeft" && dir.x !== 1) {{
    nextDir = {{ x: -1, y: 0 }};
  }} else if (key === "ArrowRight" && dir.x !== -1) {{
    nextDir = {{ x: 1, y: 0 }};
  }}
}});

// =====================================================================
// PROCESSO: MOVIMENTO, CRESCIMENTO E COLISÕES
// =====================================================================
function atualizarLogica() {{
  if (gameOver) return;

  dir = nextDir;
  let headX = snake[0].x + dir.x;
  let headY = snake[0].y + dir.y;

  // Teletransporte nas passagens abertas do labirinto
  if (headX < 0) headX = GRID_SIZE - 1;
  if (headX >= GRID_SIZE) headX = 0;
  if (headY < 0) headY = GRID_SIZE - 1;
  if (headY >= GRID_SIZE) headY = 0;

  // 1. Colisão com as paredes do labirinto
  if (MAPA[headY][headX] === 1) {{
    encerrarJogo("Você bateu na parede do labirinto!");
    return;
  }}

  // 2. Colisão com o próprio corpo da cobrinha
  if (snake.some(seg => seg.x === headX && seg.y === headY)) {{
    encerrarJogo("A cobrinha colidiu com ela mesma!");
    return;
  }}

  // Avança a cabeça
  snake.unshift({{ x: headX, y: headY }});

  // 3. Verifica se comeu a fruta (+1 ponto e cresce)
  if (food && headX === food.x && headY === food.y) {{
    score += 1;
    document.getElementById("score-val").innerText = score;
    if (score > bestScore) {{
      bestScore = score;
      localStorage.setItem("snake3d_best", bestScore);
      document.getElementById("best-val").innerText = bestScore;
    }}
    spawnFruta();
  }} else {{
    // Mantém o tamanho caso não tenha comido
    snake.pop();
  }}
}}

function encerrarJogo(motivo) {{
  gameOver = true;
  document.getElementById("death-reason").innerText = motivo;
  document.getElementById("final-score").innerText = score;
  document.getElementById("game-over-overlay").style.display = "flex";
}}

// =====================================================================
// RENDERIZAÇÃO 3D ISOMÉTRICA (BLOCOS, PAREDES, FRUTAS E COBRINHA)
// =====================================================================
function desenharCubo3D(gx, gy, altura, corTopo, corEsq, corDir, borda = "#0f172a") {{
  const p0 = isoToScreen(gx, gy, altura);
  const p1 = isoToScreen(gx + 1, gy, altura);
  const p2 = isoToScreen(gx + 1, gy + 1, altura);
  const p3 = isoToScreen(gx, gy + 1, altura);

  const b1 = isoToScreen(gx + 1, gy, 0);
  const b2 = isoToScreen(gx + 1, gy + 1, 0);
  const b3 = isoToScreen(gx, gy + 1, 0);

  // Face esquerda
  if (altura > 0) {{
    ctx.beginPath();
    ctx.moveTo(p3.x, p3.y);
    ctx.lineTo(p2.x, p2.y);
    ctx.lineTo(b2.x, b2.y);
    ctx.lineTo(b3.x, b3.y);
    ctx.closePath();
    ctx.fillStyle = corEsq;
    ctx.fill();
    ctx.strokeStyle = borda;
    ctx.lineWidth = 0.7;
    ctx.stroke();

    // Face direita
    ctx.beginPath();
    ctx.moveTo(p2.x, p2.y);
    ctx.lineTo(p1.x, p1.y);
    ctx.lineTo(b1.x, b1.y);
    ctx.lineTo(b2.x, b2.y);
    ctx.closePath();
    ctx.fillStyle = corDir;
    ctx.fill();
    ctx.stroke();
  }}

  // Face superior
  ctx.beginPath();
  ctx.moveTo(p0.x, p0.y);
  ctx.lineTo(p1.x, p1.y);
  ctx.lineTo(p2.x, p2.y);
  ctx.lineTo(p3.x, p3.y);
  ctx.closePath();
  ctx.fillStyle = corTopo;
  ctx.fill();
  ctx.strokeStyle = borda;
  ctx.lineWidth = 0.8;
  ctx.stroke();
}}

function renderizarCena(timestamp) {{
  pulsePhase += 0.08;

  if (timestamp - lastStepTime > VELOCIDADE_MS) {{
    atualizarLogica();
    lastStepTime = timestamp;
  }}

  ctx.clearRect(0, 0, canvas.width, canvas.height);

  // Renderização Painter's Algorithm (de trás para frente no eixo isométrico)
  for (let r = 0; r < GRID_SIZE; r++) {{
    for (let c = 0; c < GRID_SIZE; c++) {{
      // 1. Piso do tabuleiro
      const isPar = (r + c) % 2 === 0;
      desenharCubo3D(
        c, r, 0,
        isPar ? "#1e293b" : "#172033",
        "#0f172a", "#0f172a", "#263349"
      );

      // 2. Paredes 3D do Labirinto
      if (MAPA[r][c] === 1) {{
        desenharCubo3D(
          c, r, 18,
          "#64748b", "#475569", "#334155", "#1e293b"
        );
      }}

      // 3. Fruta 3D flutuante com sombra dinâmica
      if (food && food.x === c && food.y === r) {{
        const flutuar = Math.sin(pulsePhase) * 4 + 6;
        const centroChao = isoToScreen(c + 0.5, r + 0.5, 0);

        // Sombra no chão
        ctx.beginPath();
        ctx.ellipse(centroChao.x, centroChao.y, 9, 4.5, 0, 0, Math.PI * 2);
        ctx.fillStyle = "rgba(0, 0, 0, 0.45)";
        ctx.fill();

        // Fruta elevada em 3D
        const centroFruta = isoToScreen(c + 0.5, r + 0.5, flutuar + 8);
        ctx.font = "22px Arial";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(food.tipo.emoji, centroFruta.x, centroFruta.y);
      }}

      // 4. Segmentos da Cobrinha em 3D
      const segIndex = snake.findIndex(s => s.x === c && s.y === r);
      if (segIndex !== -1) {{
        const paleta = PALETA[colorIndex];
        const isHead = segIndex === 0;
        const altura = isHead ? 14 : 11;

        desenharCubo3D(
          c, r, altura,
          isHead ? "#ffffff" : paleta.topo,
          paleta.base,
          paleta.lateral,
          "#090d16"
        );

        // Olhos na cabeça da cobrinha
        if (isHead) {{
          const cabecaTopo = isoToScreen(c + 0.5, r + 0.5, altura + 2);
          ctx.fillStyle = "#0f172a";
          ctx.beginPath();
          ctx.arc(cabecaTopo.x - 4, cabecaTopo.y - 1, 2.2, 0, Math.PI * 2);
          ctx.arc(cabecaTopo.x + 4, cabecaTopo.y - 1, 2.2, 0, Math.PI * 2);
          ctx.fill();
        }}
      }}
    }}
  }}

  requestAnimationFrame(renderizarCena);
}}

// Inicia automaticamente
reiniciarJogo();
requestAnimationFrame(renderizarCena);
</script>
</body>
</html>
"""

components.html(html_jogo_3d, height=665, scrolling=False)

# =====================================================================
# 3. PAINEL DE ARMAZENAMENTO E INSPEÇÃO DE DADOS (PANDAS)
# =====================================================================
st.divider()
col1, col2 = st.columns([1.2, 1])

with col1:
    st.subheader("💾 Armazenamento: Registro Manual de Pontuação")
    st.write("Registre sua melhor pontuação da arena 3D na tabela persistente da sessão (`Pandas DataFrame`):")
    with st.form("form_registro"):
        c_pts, c_cor = st.columns(2)
        pts_obtidos = c_pts.number_input("Pontuação alcançada:", min_value=0, max_value=500, step=1)
        cor_usada = c_cor.selectbox("Cor da cobrinha:", [c["nome"] for c in paleta_cores])
        salvar = st.form_submit_button("📥 Salvar no Histórico")

        if salvar:
            novo_registro = pd.DataFrame([{
                "Partida": len(st.session_state.historico_partidas) + 1,
                "Data/Hora": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                "Pontuação": int(pts_obtidos),
                "Tamanho Final": int(pts_obtidos) + 3,
                "Cor Utilizada": cor_usada
            }])
            st.session_state.historico_partidas = pd.concat(
                [st.session_state.historico_partidas, novo_registro],
                ignore_index=True
            )
            st.success("Pontuação salva na memória!")

    if not st.session_state.historico_partidas.empty:
        st.dataframe(
            st.session_state.historico_partidas.sort_values(by="Pontuação", ascending=False),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.caption("Nenhuma pontuação registrada manualmente ainda.")

with col2:
    st.subheader("🧠 Memória Espacial do Labirinto (NumPy / Pandas)")
    st.write("Representação matricial em memória (`0` = livre, `1` = parede 3D):")
    st.dataframe(df_mapa, height=250, use_container_width=True)
