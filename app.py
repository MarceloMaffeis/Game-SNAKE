import streamlit as st
import streamlit.components.v1 as components

# Tenta importar pygame-ce para validação de ambiente caso o usuário rode em ambiente desktop/headless
try:
    import os
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    import pygame
    PYGAME_CE_AVAILABLE = True
except ImportError:
    PYGAME_CE_AVAILABLE = False

# Configuração da página Streamlit (ideal para mobile e desktop)
st.set_page_config(
    page_title="Snake Pro - Mouse & Touch",
    page_icon="🐍",
    layout="centered",
    initial_sidebar_state="collapsed"
)

# Estilização CSS para remover margens excessivas e otimizar a experiência mobile/touch
st.markdown(
    """
    <style>
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 1rem;
            max-width: 720px;
        }
        /* Impede o pull-to-refresh e rolagem acidental ao arrastar o dedo no jogo (mobile) */
        body {
            overscroll-behavior-y: contain;
        }
    </style>
    """,
    unsafe_allow_html=True
)

st.title("🐍 Jogo da Cobrinha (Mouse & Touch)")
st.caption("Mova o cursor do mouse ou deslize/toque na tela para guiar a cobrinha.")

# Código HTML5 + JS encapsulado para rodar a 60 FPS no navegador do cliente (PC e Mobile)
# com controle suave por direção do ponteiro/touch, frutas variadas, aumento gradual de velocidade
# e detecção de autocolisão.
GAME_HTML = """
<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<style>
    * {
        box-sizing: border-box;
        user-select: none;
        -webkit-user-select: none;
    }
    body {
        margin: 0;
        padding: 0;
        background-color: #0e1117;
        color: #ffffff;
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        overflow: hidden;
        touch-action: none; /* Bloqueia scroll durante o toque no canvas */
    }
    #hud {
        width: 100%;
        max-width: 600px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 10px 16px;
        background: #161b22;
        border: 1px solid #30363d;
        border-bottom: none;
        border-radius: 12px 12px 0 0;
        font-size: 18px;
        font-weight: bold;
    }
    .badge {
        background: #21262d;
        padding: 4px 12px;
        border-radius: 20px;
        border: 1px solid #388bfd44;
    }
    #canvas-container {
        position: relative;
        width: 100%;
        max-width: 600px;
        aspect-ratio: 1 / 1;
        background: #12161f;
        border: 2px solid #30363d;
        border-radius: 0 0 12px 12px;
        overflow: hidden;
        box-shadow: 0 10px 30px rgba(0,0,0,0.5);
    }
    canvas {
        display: block;
        width: 100%;
        height: 100%;
        cursor: crosshair;
    }
    #overlay {
        position: absolute;
        inset: 0;
        background: rgba(13, 17, 23, 0.85);
        backdrop-filter: blur(4px);
        display: none;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        text-align: center;
        padding: 20px;
        z-index: 10;
    }
    #overlay h1 {
        color: #ff4b4b;
        font-size: 2.4rem;
        margin: 0 0 10px 0;
        text-shadow: 0 2px 10px rgba(255, 75, 75, 0.4);
    }
    #overlay p {
        font-size: 1.2rem;
        color: #c9d1d9;
        margin: 0 0 24px 0;
    }
    #restart-btn {
        background: linear-gradient(135deg, #2ea043, #238636);
        color: white;
        border: none;
        padding: 14px 32px;
        font-size: 1.1rem;
        font-weight: bold;
        border-radius: 8px;
        cursor: pointer;
        box-shadow: 0 4px 14px rgba(46, 160, 67, 0.4);
        transition: transform 0.15s ease, filter 0.15s ease;
    }
    #restart-btn:hover {
        filter: brightness(1.1);
        transform: scale(1.03);
    }
    #restart-btn:active {
        transform: scale(0.97);
    }
</style>
</head>
<body>

<div id="hud">
    <div>🍎 Placar: <span id="score" class="badge">0</span></div>
    <div>⚡ Velocidade: <span id="speed-display" class="badge">1.0x</span></div>
    <div>🏆 Recorde: <span id="high-score" class="badge">0</span></div>
</div>

<div id="canvas-container">
    <canvas id="gameCanvas" width="600" height="600"></canvas>
    <div id="overlay">
        <h1>FIM DE JOGO!</h1>
        <p id="final-score-text">Você fez 0 pontos.</p>
        <button id="restart-btn" onclick="resetGame()">🔄 Reiniciar Jogo</button>
    </div>
</div>

<script>
    const canvas = document.getElementById("gameCanvas");
    const ctx = canvas.getContext("2d");
    const scoreEl = document.getElementById("score");
    const highScoreEl = document.getElementById("high-score");
    const speedEl = document.getElementById("speed-display");
    const overlay = document.getElementById("overlay");
    const finalScoreText = document.getElementById("final-score-text");

    // Configurações base
    const WIDTH = 600;
    const HEIGHT = 600;
    const INITIAL_SPEED = 2.2;      // Velocidade inicial bem lenta e amigável
    const SPEED_INCREMENT = 0.18;   // Incremento por fruta comida
    const SEGMENT_SPACING = 6;      // Distância entre os gomos da cobra
    const SNAKE_RADIUS = 11;        // Espessura da cobra
    const FRUIT_RADIUS = 13;

    // Frutas variadas
    const FRUITS = [
        { emoji: "🍎", name: "Maçã", color: "#ff4d4d" },
        { emoji: "🍌", name: "Banana", color: "#ffd11a" },
        { emoji: "🍇", name: "Uva", color: "#b366ff" },
        { emoji: "🍓", name: "Morango", color: "#ff3366" },
        { emoji: "🍊", name: "Laranja", color: "#ff944d" },
        { emoji: "🍉", name: "Melancia", color: "#33cc33" },
        { emoji: "🍒", name: "Cereja", color: "#e60039" }
    ];

    let snake = [];
    let targetLength = 18; // Número inicial de segmentos
    let angle = 0;         // Ângulo atual em radianos
    let targetAngle = 0;   // Ângulo desejado (apontando para mouse/touch)
    let speed = INITIAL_SPEED;
    let score = 0;
    let highScore = localStorage.getItem("snake_pro_highscore") || 0;
    highScoreEl.innerText = highScore;

    let currentFruit = null;
    let pointerActive = false;
    let pointerPos = { x: WIDTH / 2, y: HEIGHT / 2 };
    let isGameOver = false;
    let animationFrameId = null;

    function spawnFruit() {
        const margin = 45;
        const fruitType = FRUITS[Math.floor(Math.random() * FRUITS.length)];
        let fx, fy, valid;

        // Garante que a fruta não nasça exatamente em cima da cabeça
        do {
            valid = true;
            fx = margin + Math.random() * (WIDTH - margin * 2);
            fy = margin + Math.random() * (HEIGHT - margin * 2);

            if (snake.length > 0) {
                const dist = Math.hypot(fx - snake[0].x, fy - snake[0].y);
                if (dist < 60) valid = false;
            }
        } while (!valid);

        currentFruit = {
            x: fx,
            y: fy,
            ...fruitType,
            pulse: 0
        };
    }

    function resetGame() {
        isGameOver = false;
        overlay.style.display = "none";
        score = 0;
        speed = INITIAL_SPEED;
        targetLength = 18;
        angle = 0;
        targetAngle = 0;
        pointerActive = false;

        // Inicializa a cobrinha no centro da arena sem obstáculos
        snake = [];
        const startX = WIDTH / 2;
        const startY = HEIGHT / 2;
        for (let i = 0; i < targetLength; i++) {
            snake.push({ x: startX - i * SEGMENT_SPACING, y: startY });
        }

        updateHUD();
        spawnFruit();

        if (animationFrameId) cancelAnimationFrame(animationFrameId);
        gameLoop();
    }

    function updateHUD() {
        scoreEl.innerText = score;
        const speedMultiplier = (speed / INITIAL_SPEED).toFixed(1);
        speedEl.innerText = speedMultiplier + "x";
        if (score > highScore) {
            highScore = score;
            localStorage.setItem("snake_pro_highscore", highScore);
            highScoreEl.innerText = highScore;
        }
    }

    // Converte coordenadas de tela (Mouse ou Touch) para o sistema 600x600 do Canvas
    function updatePointerFromEvent(clientX, clientY) {
        const rect = canvas.getBoundingClientRect();
        const scaleX = WIDTH / rect.width;
        const scaleY = HEIGHT / rect.height;

        pointerPos.x = (clientX - rect.left) * scaleX;
        pointerPos.y = (clientY - rect.top) * scaleY;
        pointerActive = true;
    }

    // Eventos de Mouse (Desktop)
    canvas.addEventListener("mousemove", (e) => {
        updatePointerFromEvent(e.clientX, e.clientY);
    });
    canvas.addEventListener("mousedown", (e) => {
        updatePointerFromEvent(e.clientX, e.clientY);
    });

    // Eventos de Touch (Mobile / Tablet)
    canvas.addEventListener("touchstart", (e) => {
        e.preventDefault();
        if (e.touches.length > 0) {
            updatePointerFromEvent(e.touches[0].clientX, e.touches[0].clientY);
        }
    }, { passive: false });

    canvas.addEventListener("touchmove", (e) => {
        e.preventDefault();
        if (e.touches.length > 0) {
            updatePointerFromEvent(e.touches[0].clientX, e.touches[0].clientY);
        }
    }, { passive: false });

    // Interpolação angular suave para evitar giros instantâneos impossíveis (180° seco)
    function normalizeAngle(a) {
        while (a > Math.PI) a -= Math.PI * 2;
        while (a < -Math.PI) a += Math.PI * 2;
        return a;
    }

    function update() {
        if (isGameOver) return;

        const head = snake[0];

        // Atualiza o ângulo desejado em direção ao ponteiro do mouse ou dedo
        if (pointerActive) {
            const dx = pointerPos.x - head.x;
            const dy = pointerPos.y - head.y;
            if (Math.hypot(dx, dy) > 5) {
                targetAngle = Math.atan2(dy, dx);
            }
        }

        // Rotação suave (proporcional à velocidade para manter manobrabilidade)
        const diff = normalizeAngle(targetAngle - angle);
        const turnSpeed = 0.11 + (speed * 0.012);
        if (Math.abs(diff) < turnSpeed) {
            angle = targetAngle;
        } else {
            angle += Math.sign(diff) * turnSpeed;
        }

        // Move a cabeça
        let newX = head.x + Math.cos(angle) * speed;
        let newY = head.y + Math.sin(angle) * speed;

        // Travessia contínua nas bordas (Wrap-around) para não haver obstáculos nas paredes
        if (newX < 0) newX += WIDTH;
        if (newX > WIDTH) newX -= WIDTH;
        if (newY < 0) newY += HEIGHT;
        if (newY > HEIGHT) newY -= HEIGHT;

        // Insere nova posição da cabeça
        snake.unshift({ x: newX, y: newY });

        // Mantém o espaçamento uniforme entre os segmentos do corpo
        for (let i = 1; i < snake.length; i++) {
            const prev = snake[i - 1];
            const curr = snake[i];
            let dx = prev.x - curr.x;
            let dy = prev.y - curr.y;

            // Corrige cálculo de distância caso tenha atravessado a borda
            if (dx > WIDTH / 2) dx -= WIDTH;
            if (dx < -WIDTH / 2) dx += WIDTH;
            if (dy > HEIGHT / 2) dy -= HEIGHT;
            if (dy < -HEIGHT / 2) dy += HEIGHT;

            const dist = Math.hypot(dx, dy);
            if (dist > SEGMENT_SPACING) {
                const segAngle = Math.atan2(dy, dx);
                curr.x = prev.x - Math.cos(segAngle) * SEGMENT_SPACING;
                curr.y = prev.y - Math.sin(segAngle) * SEGMENT_SPACING;

                if (curr.x < 0) curr.x += WIDTH;
                if (curr.x > WIDTH) curr.x -= WIDTH;
                if (curr.y < 0) curr.y += HEIGHT;
                if (curr.y > HEIGHT) curr.y -= HEIGHT;
            }
        }

        // Ajusta o tamanho da cobra
        while (snake.length > targetLength) {
            snake.pop();
        }

        // Verifica colisão com a fruta
        if (currentFruit) {
            const distFruit = Math.hypot(newX - currentFruit.x, newY - currentFruit.y);
            if (distFruit < SNAKE_RADIUS + FRUIT_RADIUS) {
                score += 1;
                targetLength += 6;           // Aumenta o tamanho da cobrinha
                speed += SPEED_INCREMENT;    // Aumenta a velocidade gradualmente
                updateHUD();
                spawnFruit();
            }
        }

        // Verifica autocolisão (cabeça batendo no próprio corpo)
        // Ignora os primeiros segmentos próximos ao pescoço para permitir curvas fechadas
        const safeNeckSegments = 16;
        for (let i = safeNeckSegments; i < snake.length; i++) {
            const seg = snake[i];
            const distBody = Math.hypot(newX - seg.x, newY - seg.y);
            if (distBody < SNAKE_RADIUS * 1.25) {
                triggerGameOver();
                break;
            }
        }
    }

    function triggerGameOver() {
        isGameOver = true;
        finalScoreText.innerText = `Placar Final: ${score} ${score === 1 ? 'ponto' : 'pontos'}`;
        overlay.style.display = "flex";
    }

    function drawGrid() {
        ctx.strokeStyle = "rgba(255, 255, 255, 0.03)";
        ctx.lineWidth = 1;
        const step = 30;
        for (let x = 0; x <= WIDTH; x += step) {
            ctx.beginPath();
            ctx.moveTo(x, 0);
            ctx.lineTo(x, HEIGHT);
            ctx.stroke();
        }
        for (let y = 0; y <= HEIGHT; y += step) {
            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(WIDTH, y);
            ctx.stroke();
        }
    }

    function draw() {
        // Fundo limpo sem obstáculos
        ctx.fillStyle = "#12161f";
        ctx.fillRect(0, 0, WIDTH, HEIGHT);
        drawGrid();

        // Indicador sutil do alvo do ponteiro/toque
        if (pointerActive && !isGameOver) {
            ctx.beginPath();
            ctx.arc(pointerPos.x, pointerPos.y, 10, 0, Math.PI * 2);
            ctx.strokeStyle = "rgba(56, 139, 253, 0.35)";
            ctx.lineWidth = 2;
            ctx.stroke();
        }

        // Desenha a fruta atual
        if (currentFruit) {
            currentFruit.pulse += 0.08;
            const scale = 1 + Math.sin(currentFruit.pulse) * 0.1;

            // Brilho ao redor da fruta
            ctx.save();
            ctx.translate(currentFruit.x, currentFruit.y);
            ctx.scale(scale, scale);

            ctx.beginPath();
            ctx.arc(0, 0, FRUIT_RADIUS + 4, 0, Math.PI * 2);
            ctx.fillStyle = currentFruit.color + "33";
            ctx.fill();

            ctx.font = "24px Arial";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillText(currentFruit.emoji, 0, 2);
            ctx.restore();
        }

        // Desenha a cobrinha (da cauda para a cabeça)
        for (let i = snake.length - 1; i >= 0; i--) {
            const seg = snake[i];
            const ratio = 1 - (i / snake.length);
            const radius = Math.max(5, SNAKE_RADIUS * (0.45 + 0.55 * ratio));

            ctx.beginPath();
            ctx.arc(seg.x, seg.y, radius, 0, Math.PI * 2);

            if (i === 0) {
                ctx.fillStyle = "#3fb950"; // Cabeça verde vibrante
            } else {
                // Degradê ao longo do corpo
                ctx.fillStyle = i % 2 === 0 ? "#2ea043" : "#238636";
            }
            ctx.fill();

            // Olhos na cabeça
            if (i === 0) {
                const eyeOffset = 5;
                const eyeAngle1 = angle - 0.6;
                const eyeAngle2 = angle + 0.6;

                ctx.fillStyle = "#ffffff";
                ctx.beginPath();
                ctx.arc(seg.x + Math.cos(eyeAngle1) * eyeOffset, seg.y + Math.sin(eyeAngle1) * eyeOffset, 3, 0, Math.PI * 2);
                ctx.arc(seg.x + Math.cos(eyeAngle2) * eyeOffset, seg.y + Math.sin(eyeAngle2) * eyeOffset, 3, 0, Math.PI * 2);
                ctx.fill();

                ctx.fillStyle = "#000000";
                ctx.beginPath();
                ctx.arc(seg.x + Math.cos(eyeAngle1) * (eyeOffset + 1), seg.y + Math.sin(eyeAngle1) * (eyeOffset + 1), 1.5, 0, Math.PI * 2);
                ctx.arc(seg.x + Math.cos(eyeAngle2) * (eyeOffset + 1), seg.y + Math.sin(eyeAngle2) * (eyeOffset + 1), 1.5, 0, Math.PI * 2);
                ctx.fill();
            }
        }
    }

    function gameLoop() {
        update();
        draw();
        if (!isGameOver) {
            animationFrameId = requestAnimationFrame(gameLoop);
        }
    }

    // Inicia automaticamente
    resetGame();
</script>
</body>
</html>
"""

# Renderiza o componente do jogo no Streamlit
components.html(GAME_HTML, height=680, scrolling=False)

with st.expander("ℹ️ Como jogar e arquitetura do projeto"):
    st.markdown(
        f"""
        - **Controles:** Mova o cursor do mouse (PC) ou toque e arraste o dedo sobre a arena (Celular/Tablet). A cobrinha seguirá suavemente a direção do ponteiro.
        - **Arena:** Aberta e sem obstáculos nas bordas (atravessa de um lado para o outro).
        - **Regras:** Cada fruta variada coletada soma **1 ponto**, aumenta o comprimento da cobrinha e acelera o movimento. Colidir com o próprio corpo encerra a partida.
        - **Status `pygame-ce` no servidor:** `{"Ativo (modo headless)" if PYGAME_CE_AVAILABLE else "Não instalado no servidor (rodando via motor web integrado)"}`
        """
    )
