import sqlite3
from pathlib import Path
from datetime import date, timedelta
from flask import Flask, render_template_string, request, redirect, url_for, session
from werkzeug.security import check_password_hash, generate_password_hash
import secrets
from decimal import Decimal, InvalidOperation


app = Flask(__name__)


# TEMPO DE LOGIN — AVIDATA
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)
app.config["SESSION_REFRESH_EACH_REQUEST"] = True

# CHAVE DE SEGURANÇA PERMANENTE DO AVIDATA

ARQUIVO_CHAVE = Path(__file__).resolve().parent / ".avidata_secret_key"

if not ARQUIVO_CHAVE.exists():
    ARQUIVO_CHAVE.write_text(
        secrets.token_hex(32),
        encoding="utf-8"
    )

app.secret_key = ARQUIVO_CHAVE.read_text(encoding="utf-8").strip()

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "avidata.db"


# Conexão com o banco SQLite
def conectar_banco():
    conexao = sqlite3.connect(DATABASE)
    conexao.row_factory = sqlite3.Row
    return conexao

    

    conexao = conectar_banco()

    try:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                senha_hash TEXT NOT NULL,
                criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conexao.commit()

    finally:
        conexao.close()


# Página inicial
@app.route("/")
def inicio():

    usuario_id = session["usuario_id"]

    # TOTAL DE AVES ATIVAS
    conexao = conectar_banco()

    try:
        resultado = conexao.execute("""
            SELECT COALESCE(SUM(quantidade), 0) AS total
            FROM lotes
            WHERE situacao = 'Ativo' AND usuario_id = ?
        """, (usuario_id,)).fetchone()

        total_aves = resultado["total"]

        # OVOS PRODUZIDOS HOJE
        hoje = date.today().isoformat()

        resultado_ovos = conexao.execute("""
            SELECT COALESCE(SUM(quantidade), 0) AS total
            FROM registros_ovos
            WHERE data_coleta = ? AND usuario_id = ?
        """, (hoje, usuario_id)).fetchone()

        ovos_hoje = resultado_ovos["total"]
        # GASTOS DESTE MÊS
        mes_atual = date.today().strftime("%Y-%m")

        resultado_gastos = conexao.execute("""
            SELECT COALESCE(SUM(valor_centavos), 0) AS total
            FROM gastos
            WHERE substr(data_gasto, 1, 7) = ? AND usuario_id = ?
        """, (mes_atual, usuario_id)).fetchone()

        gastos_mes_formatado = formatar_moeda(
            resultado_gastos["total"]
        )

        # PRODUÇÃO DE OVOS NA SEMANA


        hoje = date.today()

        # Descobrir a segunda-feira desta semana
        inicio_semana = hoje - timedelta(days=(hoje.weekday() + 1) % 7)

        # Descobrir o domingo
        fim_semana = inicio_semana + timedelta(days=6)

        # Consultar os ovos registrados na semana
        registros_semana = conexao.execute("""
            SELECT
                data_coleta,
                SUM(quantidade) AS total
            FROM registros_ovos
            WHERE data_coleta BETWEEN ? AND ? AND usuario_id = ?
            GROUP BY data_coleta
        """, (
            inicio_semana.isoformat(),
            fim_semana.isoformat(),
            usuario_id
        )).fetchall()

        # Organizar os resultados por data
        ovos_por_dia = {
            registro["data_coleta"]: registro["total"]
            for registro in registros_semana
        }

        # Preparar os sete dias do gráfico
        nomes_dias = [
    "Dom", "Seg", "Ter", "Qua",
    "Qui", "Sex", "Sáb"
]

        dados_ovos_semana = []

        for indice, nome_dia in enumerate(nomes_dias):

            data_dia = inicio_semana + timedelta(days=indice)

            quantidade = ovos_por_dia.get(
                data_dia.isoformat(), 0
            )

            dados_ovos_semana.append({
                "dia": nome_dia,
                "data": data_dia.strftime("%d/%m"),
                "quantidade": quantidade
            })


        # DEFINIR A ALTURA DAS BARRAS
        maior_quantidade = max(
            (item["quantidade"] for item in dados_ovos_semana),
            default=0
        )

        for item in dados_ovos_semana:
            item["altura"] = (
                round(item["quantidade"] / maior_quantidade * 100)
                if maior_quantidade > 0 else 0
            )

        # GRÁFICO DE GASTOS MENSAIS

        registros_gastos_mensais = conexao.execute("""
            SELECT
                substr(data_gasto, 1, 7) AS mes,
                SUM(valor_centavos) AS total_centavos
            FROM gastos
            WHERE usuario_id = ?
            GROUP BY substr(data_gasto, 1, 7)
            ORDER BY mes DESC
            LIMIT 6
        """, (usuario_id,)).fetchall()

        dados_gastos_mensais = []

        for registro in reversed(registros_gastos_mensais):
            mes = registro["mes"]
            valor_centavos = registro["total_centavos"]

            dados_gastos_mensais.append({
                "mes": mes[5:7] + "/" + mes[:4],
                "valor": valor_centavos / 100,
                "valor_formatado": formatar_moeda(valor_centavos)
            })

        # POSIÇÃO DOS PONTOS NO GRÁFICO

        maior_gasto = max(
            (item["valor"] for item in dados_gastos_mensais),
            default=0
        )

        quantidade_meses = len(dados_gastos_mensais)

        for indice, item in enumerate(dados_gastos_mensais):

            if quantidade_meses > 1:
                item["x"] = round(
                    65 + indice * 410 / (quantidade_meses - 1),
                    1
                )
            else:
                item["x"] = 270

            item["y"] = (
                round(205 - item["valor"] / maior_gasto * 130, 1)
                if maior_gasto > 0 else 205
            )


        # EVOLUÇÃO DO PLANTEL

        lotes_historico = conexao.execute("""
            SELECT id, quantidade, data_entrada
            FROM lotes
            WHERE situacao = 'Ativo' AND usuario_id = ?
        """, (usuario_id,)).fetchall()

        movimentos_historico = conexao.execute("""
            SELECT lote_id, data_movimentacao, tipo, quantidade
            FROM movimentacoes
            WHERE usuario_id = ?
        """, (usuario_id,)).fetchall()

        dados_evolucao_plantel = []

        hoje = date.today()

        if lotes_historico:
            primeira_data = min(
                lote["data_entrada"]
                for lote in lotes_historico
            )

            mes_atual = date.fromisoformat(
                primeira_data
            ).replace(day=1)

        else:
            mes_atual = hoje.replace(day=1)

        

        while mes_atual <= hoje:

            if mes_atual.month == 12:
                proximo_mes = date(
                    mes_atual.year + 1, 1, 1
                )
            else:
                proximo_mes = date(
                    mes_atual.year,
                    mes_atual.month + 1,
                    1
                )

            fim_mes = min(
                proximo_mes - timedelta(days=1),
                hoje
            )

            total_mes = 0

            for lote in lotes_historico:

                if lote["data_entrada"] > fim_mes.isoformat():
                    continue

                saldo = lote["quantidade"]

                for mov in movimentos_historico:

                    if (
                        mov["lote_id"] == lote["id"]
                        and mov["data_movimentacao"] > fim_mes.isoformat()
                    ):

                        if mov["tipo"] == "Entrada":
                            saldo -= mov["quantidade"]

                        elif mov["tipo"] == "Saída":
                            saldo += mov["quantidade"]

                total_mes += saldo

            dados_evolucao_plantel.append({
                "mes": mes_atual.strftime("%m/%Y"),
                "total": total_mes
            })

            mes_atual = proximo_mes

# CONFERIR OS DADOS DA EVOLUÇÃO DO PLANTEL

        print("Total atual de aves:", total_aves)

        print("Evolução do plantel:")

        for item in dados_evolucao_plantel:
            print(item["mes"], "-", item["total"], "aves")

        # PREPARAR O GRÁFICO DE EVOLUÇÃO DO PLANTEL

        dados_evolucao_plantel = dados_evolucao_plantel[-6:]

        maior_total_plantel = max(
            (item["total"] for item in dados_evolucao_plantel),
            default=0
        )

        quantidade_meses_plantel = len(dados_evolucao_plantel)

        for indice, item in enumerate(dados_evolucao_plantel):

            if quantidade_meses_plantel > 1:
                item["x"] = round(
                    70 + indice * 400 / (quantidade_meses_plantel - 1),
                    1
                )
            else:
                item["x"] = 270

            item["y"] = (
                round(
                    210 - item["total"] / maior_total_plantel * 150,
                    1
                )
                if maior_total_plantel > 0 else 210
            )

    finally:
        conexao.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="pt-br">

    <head>
        <meta charset="UTF-8">
        <title>Início — AviData</title>

        <style>
            body {
                font-family: Arial, sans-serif;
                background: #F6F3EB;
                color: #303630;
                margin: 0;
                padding: 40px 40px 40px 285px;
                min-height: 100vh;
                box-sizing: border-box;
                display: flex;
                flex-direction: column;
            }

            h1 {
                color: #31523D;
            }

            .rodape-avidata {
                margin-top: auto;
                padding: 20px 0;
                border-top: 1px solid #DDE4D9;
                display: flex;
                justify-content: space-between;
                align-items: center;
                font-size: 13px;
                color: #778177;
            }

/* MENU LATERAL DO AVIDATA */

.menu-lateral {
    position: fixed;
    top: 0;
    left: 0;
    width: 240px;
    height: 100vh;
    background: #24543D;
    padding: 35px 20px;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
}

.menu-lateral h2 {
    color: #FFFFFF;
    font-size: 30px;
    margin: 0 0 35px;
}

.menu-lateral nav {
    display: flex;
    flex-direction: column;
    gap: 12px;
}

.menu-lateral a {
    color: #DCE9D8;
    text-decoration: none;
    padding: 14px;
    border-radius: 8px;
    font-size: 16px;
}

.menu-lateral a:hover,
.menu-lateral a.ativo {
    background: #3F7854;
    color: #FFFFFF;
}

.menu-lateral form {
    margin-top: auto;
}

.menu-lateral button {
    background: transparent;
    color: #FFFFFF;
    border: 1px solid #DCE9D8;
    padding: 12px;
    border-radius: 8px;
    cursor: pointer;
    width: 100%;
}

.conteudo-inicial {
    flex: 1;
}

@media (max-width: 750px) {
    body {
        padding: 20px;
    }

    .menu-lateral {
        position: static;
        width: auto;
        height: auto;
        margin: -20px -20px 24px;
    }

    .menu-lateral form {
        margin-top: 20px;
    }
}


/* INDICADORES DA PÁGINA INICIAL */

.indicadores-inicio {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 24px;
    margin-top: 40px;
}

.cartao-indicador {
    background: #FFFFFF;
    border: 1px solid #DDE4D9;
    border-radius: 15px;
    padding: 30px;
    min-width: 0;
}

.cartao-indicador h2 {
    color: #606C61;
    font-size: 20px;
    font-weight: 500;
    margin: 0 0 20px;
}

.cartao-indicador p {
    color: #31523D;
    font-size: 42px;
    font-weight: bold;
    margin: 0;
}

@media (max-width: 1050px) {
    .indicadores-inicio {
        grid-template-columns: 1fr;
    }
}


/* GRÁFICOS DA PÁGINA INICIAL */

.graficos-inicio {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 24px;
    margin-top: 40px;
}

.cartao-grafico {
    background: #FFFFFF;
    border: 1px solid #DDE4D9;
    border-radius: 15px;
    padding: 24px;
    min-width: 0;
}

.cartao-grafico h2 {
    color: #31523D;
    font-size: 22px;
    margin: 0 0 30px;
}

.barras-semana {
    display: grid;
    grid-template-columns: repeat(7, minmax(0, 1fr));
    gap: 10px;
}

.coluna-dia {
    display: flex;
    flex-direction: column;
    align-items: center;
    min-width: 0;
}

.quantidade-dia {
    font-size: 13px;
    font-weight: bold;
    margin-bottom: 8px;
}

.area-barra {
    width: 100%;
    height: 200px;
    display: flex;
    justify-content: center;
    align-items: flex-end;
    border-bottom: 1px solid #DDE4D9;
}

.barra-ovos {
    width: 80%;
    max-width: 45px;
    background: #31523D;
    border-radius: 4px 4px 0 0;
}

.nome-dia {
    font-size: 13px;
    margin-top: 10px;
}

.aviso-ovos {
    color: #606C61;
    font-size: 14px;
    text-align: center;
    margin-top: 20px;
}

@media (max-width: 1050px) {
    .graficos-inicio {
        grid-template-columns: 1fr;
    }
}

/* GRÁFICO COLORIDO DE GASTOS MENSAIS */

.grafico-linha-mensal {
    display: block;
    width: 100%;
    height: auto;
    margin-top: 20px;
}

.grafico-linha-mensal text {
    font-family: Arial, sans-serif;
}

.grafico-linha-mensal circle {
    transition: r 0.2s ease;
}

.grafico-linha-mensal circle:hover {
    r: 9;
}


/* CORES DOS DIAS DA SEMANA */

/* DOMINGO - AZUL ROYAL */
.coluna-dia:nth-child(1) {
    --cor-dia: #2563EB;
}

/* SEGUNDA - ROXO */
.coluna-dia:nth-child(2) {
    --cor-dia: #7C3AED;
}

/* TERÇA - TURQUESA */
.coluna-dia:nth-child(3) {
    --cor-dia: #0891B2;
}

/* QUARTA - DOURADO */
.coluna-dia:nth-child(4) {
    --cor-dia: #D4A017;
}

/* QUINTA - VERDE ESMERALDA */
.coluna-dia:nth-child(5) {
    --cor-dia: #16A34A;
}

/* SEXTA - LARANJA */
.coluna-dia:nth-child(6) {
    --cor-dia: #F97316;
}

/* SÁBADO - ROSA MAGENTA */
.coluna-dia:nth-child(7) {
    --cor-dia: #DB2777;
}

/* APLICAR AS CORES NAS BARRAS */

.coluna-dia .barra-ovos {
    background-color: var(--cor-dia);
}

/* DESTACAR OS NOMES DOS DIAS */

.coluna-dia .nome-dia {
    color: var(--cor-dia);
    font-weight: bold;
}

/* EVOLUÇÃO DO PLANTEL */

/* GRÁFICO EVOLUÇÃO DO PLANTEL */

.grafico-area-plantel {
    display: block;
    width: 100%;
    height: 460px;
    max-height: none;
    margin-top: 20px;
}

.grafico-area-plantel text {
    font-family: Arial, sans-serif;
}

.observacao-plantel {
    color: #64748B;
    font-size: 13px;
    margin-top: 15px;
}


/* NOVA ORGANIZAÇÃO DOS GRÁFICOS */

.graficos-inicio {
    display: grid;
    grid-template-columns: 1.2fr 1fr;
    grid-template-areas:
        "plantel ovos"
        "plantel gastos";
    gap: 24px;
    align-items: stretch;
}

/* PRODUÇÃO DE OVOS — DIREITA, EM CIMA */

.graficos-inicio > .cartao-grafico:nth-child(1) {
    grid-area: ovos;
}

/* GASTOS MENSAIS — DIREITA, EMBAIXO */

.graficos-inicio > .cartao-grafico:nth-child(2) {
    grid-area: gastos;
}

/* EVOLUÇÃO DO PLANTEL — ESQUERDA */

.graficos-inicio > .grafico-plantel {
    grid-area: plantel;
    grid-column: 1;
    grid-row: 1 / 3;
    width: 100%;
    box-sizing: border-box;
    min-width: 0;
}

/* ORGANIZAÇÃO EM TELAS MENORES */

@media (max-width: 1050px) {
    .graficos-inicio {
        grid-template-columns: 1fr;
        grid-template-areas:
            "plantel"
            "ovos"
            "gastos";
    }

    .graficos-inicio > .grafico-plantel {
        grid-column: 1;
        grid-row: auto;
    }
}


/* CENTRALIZAR A EVOLUÇÃO DO PLANTEL */

.graficos-inicio > .grafico-plantel {
    display: flex;
    flex-direction: column;
}

.graficos-inicio > .grafico-plantel .grafico-area-plantel {
    width: 100%;
    height: auto;
    max-height: none;
    margin-top: auto;
    margin-bottom: auto;
}

.graficos-inicio > .grafico-plantel .observacao-plantel {
    margin-top: 0;
}

        </style>
    </head>

<body>

    <!-- MENU LATERAL -->
    <aside class="menu-lateral">

        <h2>AviData</h2>

        <nav>
            <a href="{{ url_for('inicio') }}" class="ativo">
                🏠 Início
            </a>

            <a href="{{ url_for('listar_lotes') }}">
                🐓 Meu Criatório
            </a>

            <a href="{{ url_for('pagina_gastos') }}">
                💰 Gastos
            </a>
        </nav>

        <form action="/sair" method="POST">
            <button type="submit">
                Sair do sistema
            </button>
        </form>

    </aside>

    <!-- CONTEÚDO DA PÁGINA INICIAL -->
    <main class="conteudo-inicial">

        <h1>Bem-vindo ao AviData!</h1>

        <p>Sistema de Gestão de Pequenos Criatórios</p>

        
<!-- INDICADORES DA PÁGINA INICIAL -->

<section class="indicadores-inicio">

    <div class="cartao-indicador">
        <h2>Total de aves</h2>
        <p>{{ total_aves }}</p>
    </div>

    <div class="cartao-indicador">
        <h2>Ovos de hoje</h2>
        <p>{{ ovos_hoje }}</p>
    </div>

    <div class="cartao-indicador">
        <h2>Gastos deste mês</h2>
        <p>{{ gastos_mes_formatado }}</p>
    </div>

</section>

<!-- GRÁFICOS DA PÁGINA INICIAL -->

<section class="graficos-inicio">

    <!-- PRODUÇÃO DE OVOS NA SEMANA -->

    <div class="cartao-grafico">

        <h2>Produção de ovos na semana</h2>

        <div class="barras-semana">

            {% for item in dados_ovos_semana %}

            <div class="coluna-dia">

                <span class="quantidade-dia">
                    {{ item.quantidade }}
                </span>

                <div class="area-barra">

                    <div class="barra-ovos"
                         style="height: {{ item.altura }}%;">
                    </div>

                </div>

                <span class="nome-dia">
                    {{ item.dia }}
                </span>

            </div>

            {% endfor %}

        </div>

        {% if dados_ovos_semana | sum(attribute='quantidade') == 0 %}
            <p class="aviso-ovos">
                Nenhuma produção registrada nesta semana.
            </p>
        {% endif %}

    </div>

    
<!-- GRÁFICO DE GASTOS MENSAIS -->

<div class="cartao-grafico">

    <h2>Gastos mensais</h2>

    {% if dados_gastos_mensais %}

    <svg class="grafico-linha-mensal"
         viewBox="0 0 540 270"
         role="img"
         aria-label="Evolução mensal dos gastos">

        <!-- LINHAS DE REFERÊNCIA -->

        <line x1="45" y1="75" x2="495" y2="75"
              stroke="#E5E7EB" stroke-width="1"/>

        <line x1="45" y1="140" x2="495" y2="140"
              stroke="#E5E7EB" stroke-width="1"/>

        <line x1="45" y1="205" x2="495" y2="205"
              stroke="#E5E7EB" stroke-width="1"/>

        <!-- PREENCHIMENTO LILÁS -->

        <polygon
            points="
                {{ dados_gastos_mensais[0].x }},205
                {% for item in dados_gastos_mensais %}
                    {{ item.x }},{{ item.y }}
                {% endfor %}
                {{ dados_gastos_mensais[-1].x }},205
            "
            fill="#DDD6FE"
            opacity="0.75"
        />

        <!-- LINHA ROXA -->

        <polyline
            points="
                {% for item in dados_gastos_mensais %}
                    {{ item.x }},{{ item.y }}
                {% endfor %}
            "
            fill="none"
            stroke="#7C3AED"
            stroke-width="4"
            stroke-linecap="round"
            stroke-linejoin="round"
        />

        <!-- PONTOS, VALORES E MESES -->

        {% for item in dados_gastos_mensais %}

        <circle
            cx="{{ item.x }}"
            cy="{{ item.y }}"
            r="6"
            fill="#F97316"
            stroke="#FFFFFF"
            stroke-width="2"
        />

        <text
            x="{{ item.x }}"
            y="{{ item.y - 17 }}"
            text-anchor="middle"
            fill="#4C1D95"
            font-size="13"
            font-weight="bold">
            {{ item.valor_formatado }}
        </text>

        <text
            x="{{ item.x }}"
            y="235"
            text-anchor="middle"
            fill="#606C61"
            font-size="13">
            {{ item.mes }}
        </text>

        {% endfor %}

    </svg>

    {% else %}

        <p>Nenhuma despesa registrada.</p>

    {% endif %}

</div>


<!-- GRÁFICO DE EVOLUÇÃO DO PLANTEL -->

<div class="cartao-grafico grafico-plantel">

    <h2>Evolução do plantel</h2>

    {% if dados_evolucao_plantel %}

    <svg class="grafico-area-plantel"
         viewBox="0 0 540 270"
         role="img"
         aria-label="Evolução estimada do número de aves">

        <defs>
            <linearGradient id="gradiente-plantel"
                            x1="0" y1="0"
                            x2="0" y2="1">

                <stop offset="0%"
                      stop-color="#22D3EE"
                      stop-opacity="0.65"/>

                <stop offset="100%"
                      stop-color="#DBEAFE"
                      stop-opacity="0.35"/>

            </linearGradient>
        </defs>

        <!-- LINHAS DE REFERÊNCIA -->

        <line x1="50" y1="60" x2="490" y2="60"
              stroke="#E5E7EB"/>

        <line x1="50" y1="135" x2="490" y2="135"
              stroke="#E5E7EB"/>

        <line x1="50" y1="210" x2="490" y2="210"
              stroke="#E5E7EB"/>

        <!-- ÁREA TURQUESA -->

        <polygon
            points="
                {{ dados_evolucao_plantel[0].x }},210

                {% for item in dados_evolucao_plantel %}
                    {{ item.x }},{{ item.y }}
                {% endfor %}

                {{ dados_evolucao_plantel[-1].x }},210
            "
            fill="url(#gradiente-plantel)"
        />

        <!-- LINHA AZUL -->

        <polyline
            points="
                {% for item in dados_evolucao_plantel %}
                    {{ item.x }},{{ item.y }}
                {% endfor %}
            "
            fill="none"
            stroke="#2563EB"
            stroke-width="4"
            stroke-linecap="round"
            stroke-linejoin="round"
        />

        <!-- PONTOS E VALORES -->

        {% for item in dados_evolucao_plantel %}

        <circle
            cx="{{ item.x }}"
            cy="{{ item.y }}"
            r="7"
            fill="#06B6D4"
            stroke="#FFFFFF"
            stroke-width="2"
        />

        <text
            x="{{ item.x }}"
            y="{{ item.y - 17 }}"
            text-anchor="middle"
            fill="#1E40AF"
            font-size="15"
            font-weight="bold">
            {{ item.total }} aves
        </text>

        <text
            x="{{ item.x }}"
            y="240"
            text-anchor="middle"
            fill="#475569"
            font-size="13">
            {{ item.mes }}
        </text>

        {% endfor %}

    </svg>

    <p class="observacao-plantel">
        Evolução estimada a partir dos lotes atuais
        e das movimentações registradas.
    </p>

    {% else %}

        <p>Nenhum dado disponível para o período.</p>

    {% endif %}

</div>

</section>

    </main>
        <footer class="rodape-avidata">
            <span>© 2026 AviData · Protótipo acadêmico</span>
            <span>Versão MVP</span>
        </footer>

    </body>
    </html>
""",
    total_aves=total_aves,
    ovos_hoje=ovos_hoje,
gastos_mes_formatado=gastos_mes_formatado,
dados_ovos_semana=dados_ovos_semana,
dados_gastos_mensais=dados_gastos_mensais,
dados_evolucao_plantel=dados_evolucao_plantel
)

# Cadastro e consulta dos lotes
@app.route("/lotes", methods=["GET", "POST"])
def listar_lotes():

    usuario_id = session["usuario_id"]
    erro = None

    # CADASTRAR LOTE
    if request.method == "POST":

        codigo = request.form.get("codigo", "").strip().upper()
        tipo_ave = request.form.get("tipo_ave", "").strip()
        quantidade = request.form.get("quantidade", "").strip()
        data_entrada = request.form.get("data_entrada", "").strip()
        situacao = request.form.get("situacao", "Ativo")

        try:
            quantidade = int(quantidade)
            date.fromisoformat(data_entrada)

            if not codigo or not tipo_ave or quantidade < 0:
                raise ValueError("Preencha os campos corretamente.")

            if situacao not in ("Ativo", "Inativo"):
                raise ValueError("Situação inválida.")

            conexao = conectar_banco()

            try:
                conexao.execute("""
                    INSERT INTO lotes
                    (codigo, tipo_ave, quantidade, data_entrada, situacao, usuario_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    codigo,
                    tipo_ave,
                    quantidade,
                    data_entrada,
                    situacao,
                    usuario_id
                ))

                conexao.commit()

            finally:
                conexao.close()

            return redirect(url_for("listar_lotes"))

        except ValueError:
            erro = "Confira os campos do cadastro."

        except sqlite3.IntegrityError:
            erro = "Não foi possível cadastrar. Verifique se o código do lote já existe."

    # CONSULTAR LOTES
    conexao = conectar_banco()

    try:
        lotes = conexao.execute(
            "SELECT * FROM lotes WHERE usuario_id = ? ORDER BY id DESC",
            (usuario_id,)
        ).fetchall()
        registros_ovos = conexao.execute("""
    SELECT
        r.id,
        l.codigo,
        l.tipo_ave,
        r.data_coleta,
        r.quantidade,
        r.observacoes
    FROM registros_ovos r
    JOIN lotes l ON r.lote_id = l.id
    WHERE r.usuario_id = ? AND l.usuario_id = ?
    ORDER BY r.data_coleta DESC, r.id DESC
""", (usuario_id, usuario_id)).fetchall()
    finally:
        conexao.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="pt-br">

    <head>
        <meta charset="UTF-8">
        <title>Meu Criatório — AviData</title>

        <style>
body {
    font-family: Arial, sans-serif;
    background: #F6F3EB;
    color: #303630;
    margin: 0;
    padding: 40px 40px 40px 285px;
    box-sizing: border-box;
    min-height: 100vh;
}

            h1, h2 {
                color: #24543D;
            }

            .formulario {
                background: white;
                padding: 24px;
                border-radius: 10px;
                margin-bottom: 30px;
            }

            input, select {
                padding: 10px;
                margin: 8px;
                border: 1px solid #B8CEB8;
                border-radius: 6px;
            }

            button {
                background: #3F7854;
                color: white;
                padding: 12px 20px;
                border: none;
                border-radius: 8px;
                cursor: pointer;
            }

            table {
                width: 100%;
                background: white;
                border-collapse: collapse;
            }

            th {
                background: #24543D;
                color: white;
                padding: 12px;
            }

            td {
                border: 1px solid #B8CEB8;
                padding: 12px;
            }

            .erro {
                color: #A52A2A;
            }

/* MENU LATERAL — MEU CRIATÓRIO */

.menu-lateral {
    position: fixed;
    top: 0;
    left: 0;
    width: 240px;
    height: 100vh;
    background: #24543D;
    padding: 35px 20px;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
}

.menu-lateral h2 {
    color: #FFFFFF;
    font-size: 30px;
    margin: 0 0 35px;
}

.menu-lateral nav {
    display: flex;
    flex-direction: column;
    gap: 12px;
}

.menu-lateral a {
    color: #DCE9D8;
    text-decoration: none;
    padding: 14px;
    border-radius: 8px;
    font-size: 16px;
}

.menu-lateral a:hover,
.menu-lateral a.ativo {
    background: #3F7854;
    color: #FFFFFF;
}

.menu-lateral form {
    margin-top: auto;
}

.menu-lateral button {
    background: transparent;
    color: #FFFFFF;
    border: 1px solid #DCE9D8;
    padding: 12px;
    border-radius: 8px;
    cursor: pointer;
    width: 100%;
}

@media (max-width: 750px) {
    body {
        padding: 20px;
    }

    .menu-lateral {
        position: static;
        width: auto;
        height: auto;
        margin: -20px -20px 24px;
    }

    .menu-lateral form {
        margin-top: 20px;
    }
}


/* PADRONIZAÇÃO DOS BOTÕES EDITAR E EXCLUIR */

.acoes-tabela {
    white-space: nowrap;
}

.acoes-tabela a,
.acoes-tabela button {
    display: inline-flex;
    align-items: center;
    justify-content: center;

    min-width: 85px;
    height: 36px;
    padding: 0 12px;

    border-radius: 8px;
    border: 1px solid;
    box-sizing: border-box;

    font-family: Arial, sans-serif;
    font-size: 14px;
    font-weight: 600;
    text-decoration: none;

    margin: 0;
    cursor: pointer;
    vertical-align: middle;
}

/* BOTÃO EDITAR */

.acoes-tabela a {
    background: #E8F0EA;
    color: #24543D;
    border-color: #B8CEB8;
    margin-right: 12px;
}

/* BOTÃO EXCLUIR */

.acoes-tabela button {
    background: #FBE8E7;
    color: #A12A27;
    border-color: #E5B5B2;
}

/* FORMULÁRIO DE EXCLUSÃO */

.acoes-tabela form {
    display: inline;
    margin: 0;
    padding: 0;
    background: transparent;
    border: none;
}

/* EFEITO AO PASSAR O MOUSE */

.acoes-tabela a:hover {
    background: #D5E7D9;
}

.acoes-tabela button:hover {
    background: #F5D2D0;
}


/* AJUSTAR COLUNAS DAS TABELAS — MEU CRIATÓRIO */

/* Coluna Ações: somente o espaço dos botões */
table th:last-child,
table td:last-child {
    width: 1%;
    white-space: nowrap;
}

/* Penúltima coluna: aproveitar melhor o espaço */
table th:nth-last-child(2),
table td:nth-last-child(2) {
    width: 25%;
}

/* Manter os botões alinhados */
td.acoes-tabela {
    white-space: nowrap;
}

/* Evitar espaçamento desnecessário nos formulários */
td.acoes-tabela form {
    display: inline-block;
    margin: 0;
    padding: 0;
    vertical-align: middle;
}


/* TOTAL DE AVES — MEU CRIATÓRIO */

/* TOTAL DE AVES — ABAIXO DA COLUNA LOTE */

.total-aves-criatorio {
    display: flex;
    align-items: center;
    justify-content: center;

    width: 13%;
    box-sizing: border-box;

    margin: 15px 0 30px 0;
    padding: 12px 6px;

    background: #FFFFFF;
    border: 1px solid #DDE4D9;
    border-radius: 8px;

    color: #24543D;
    font-size: 14px;
    white-space: nowrap;
}

        </style>
    </head>

    <body>

<!-- MENU LATERAL DO AVIDATA -->

<aside class="menu-lateral">

    <h2>AviData</h2>

    <nav>

        <a href="{{ url_for('inicio') }}">
            🏠 Início
        </a>

        <a href="{{ url_for('listar_lotes') }}" class="ativo">
            🐓 Meu Criatório
        </a>

        <a href="{{ url_for('pagina_gastos') }}">
            💰 Gastos
        </a>

    </nav>

    <form action="/sair" method="POST">
        <button type="submit">
            Sair do sistema
        </button>
    </form>

</aside>   

<h1 id="minhas-aves">Meu Criatório</h1>

        <div class="formulario">

<h2>Cadastrar aves</h2>

            {% if erro %}
                <p class="erro">{{ erro }}</p>
            {% endif %}

            <form method="POST">

                <input
                    type="text"
                    name="codigo"
                    placeholder="Código do lote"
                    required
                >

                <input
                    type="text"
                    name="tipo_ave"
                    placeholder="Tipo de ave"
                    required
                >

                <input
                    type="number"
                    name="quantidade"
                    placeholder="Quantidade"
                    min="0"
                    required
                >

                <input
                    type="date"
                    name="data_entrada"
                    required
                >

                <select name="situacao">
                    <option value="Ativo">Ativo</option>
                    <option value="Inativo">Inativo</option>
                </select>

 <button type="submit" style="margin-left: 8px;">
    Cadastrar aves
</button>

            </form>

        </div>

        <h2>Aves cadastradas</h2>

        <table>

            <tr>
                <th>Lote</th>
                <th>Tipo de ave</th>
                <th>Quantidade</th>
                <th>Entrada</th>
                <th>Situação</th>
                <th>Ações</th>
            </tr>

            {% for lote in lotes %}

            <tr>
                <td>{{ lote.codigo }}</td>
                <td>{{ lote.tipo_ave }}</td>
                <td>{{ lote.quantidade }}</td>
                <td>{{ lote.data_entrada[8:10] }}/{{ lote.data_entrada[5:7] }}/{{ lote.data_entrada[0:4] }}</td>
                <td>{{ lote.situacao }}</td>
                <td class="acoes-tabela">
    <a href="{{ url_for('editar_lote', lote_id=lote.id) }}">
        Editar
    </a>

    <form
        action="{{ url_for('excluir_lote', lote_id=lote.id) }}"
        method="POST"
        style="display: inline;"
        onsubmit="return confirm('Tem certeza que deseja excluir este lote?');"
    >
        <button type="submit">
            Excluir
        </button>
    </form>
</td>
            </tr>

            {% endfor %}

        </table>

        
<!-- TOTAL DE AVES ATIVAS -->

<div class="total-aves-criatorio">
    <strong>
        Total de aves:
        {{ lotes | selectattr('situacao', 'equalto', 'Ativo') | sum(attribute='quantidade') }}
    </strong>
</div>

        {% if not lotes %}
            <p>Nenhum lote cadastrado ainda.</p>
        {% endif %}

  <!-- ENTRADAS E SAÍDAS DE AVES -->

<section id="movimentacoes" style="margin-top: 40px;">



    <div class="formulario">

        <h2>Registrar movimentação de aves</h2>

        <form action="{{ url_for('pagina_movimentacoes') }}" method="POST">

            <select name="lote_id" required>
                <option value="">Selecione o lote</option>

                {% for lote in lotes %}
                <option value="{{ lote.id }}">
                    {{ lote.codigo }} - {{ lote.tipo_ave }}
                </option>
                {% endfor %}
            </select>

            <select name="tipo" required>
                <option value="">Movimentação</option>
                <option value="Entrada">Entrada</option>
                <option value="Saída">Saída</option>
            </select>

            <input
                type="date"
                name="data_movimentacao"
                required
            >

            <input
                type="number"
                name="quantidade"
                placeholder="Quantidade"
                min="1"
                required
            >

            <input
                type="text"
                name="motivo"
                placeholder="Motivo"
                required
            >

            <button type="submit">
                Registrar movimentação
            </button>

        </form>

    </div>
<!-- HISTÓRICO DE MOVIMENTAÇÕES -->

<h2>Histórico de movimentações</h2>

<table>
    <tr>
        <th>Data</th>
        <th>Lote</th>
        <th>Movimentação</th>
        <th>Quantidade</th>
        <th>Motivo</th>
        <th>Ações</th>
    </tr>

    {% for mov in movimentacoes %}
    <tr>
<td>{{ mov.data_movimentacao[8:10] }}/{{ mov.data_movimentacao[5:7] }}/{{ mov.data_movimentacao[0:4] }}</td>
        <td>{{ mov.codigo }}</td>
        <td>{{ mov.tipo }}</td>
        <td>{{ mov.quantidade }}</td>
        <td>{{ mov.motivo }}</td>

<td class="acoes-tabela">
    <a href="{{ url_for('editar_movimentacao', mov_id=mov.id) }}">
        Editar
    </a>

    <form
        action="{{ url_for('excluir_movimentacao', mov_id=mov.id) }}"
        method="POST"
        style="display: inline;"
        onsubmit="return confirm('Tem certeza que deseja excluir esta movimentação?');"
    >
        <button type="submit">
            Excluir
        </button>
    </form>
</td>
    </tr>
    {% endfor %}
</table>

{% if not movimentacoes %}
    <p>Nenhuma movimentação registrada.</p>
{% endif %}
    
</section>
        
        <!-- SEÇÃO REGISTRO DE OVOS -->

<section id="registro-ovos" style="margin-top: 40px;">

  

    <div class="formulario">

        <h2>Registrar produção de ovos</h2>

        <form action="{{ url_for('registrar_ovos') }}" method="POST">

            <select name="lote_id" required>
                <option value="">Selecione o lote</option>

                {% for lote in lotes %}
                <option value="{{ lote.id }}">
                    {{ lote.codigo }} - {{ lote.tipo_ave }}
                </option>
                {% endfor %}
            </select>

            <input
                type="date"
                name="data_coleta"
                required
            >

            <input
                type="number"
                name="quantidade"
                placeholder="Quantidade de ovos"
                min="0"
                required
            >

            <input
                type="text"
                name="observacoes"
                placeholder="Observações"
            >

            <button type="submit">
                Registrar ovos
            </button>

        </form>

    </div>

    <h2>Histórico da produção</h2>

    <table>
        <tr>
            <th>Lote</th>
            <th>Tipo de ave</th>
            <th>Data</th>
            <th>Quantidade</th>
            <th>Observações</th>
            <th>Ações</th>
        </tr>

        {% for registro in registros_ovos %}
        <tr>
            <td>{{ registro.codigo }}</td>
            <td>{{ registro.tipo_ave }}</td>
            <td>{{ registro.data_coleta[8:10] }}/{{ registro.data_coleta[5:7] }}/{{ registro.data_coleta[0:4] }}</td>
            <td>{{ registro.quantidade }}</td>
            <td>{{ registro.observacoes }}</td>
            <td class="acoes-tabela">
                <a href="{{ url_for('editar_ovos', registro_id=registro.id) }}">
                    Editar
                </a>

                <form
                    action="{{ url_for('excluir_ovos', registro_id=registro.id) }}"
                    method="POST"
                    style="display: inline;"
                    onsubmit="return confirm('Tem certeza que deseja excluir este registro de ovos?');"
                >
                    <button type="submit">
                        Excluir
                    </button>
                </form>
            </td>
        </tr>
        {% endfor %}
    </table>

    {% if not registros_ovos %}
        <p>Nenhuma produção registrada ainda.</p>
    {% endif %}

   
    </section>

      <footer style="
    margin-top: 50px;
    padding: 20px 0;
    border-top: 1px solid #DDE4D9;
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-family: Arial, sans-serif;
    font-size: 13px;
    color: #778177;
">
    <span>© 2026 AviData · Protótipo acadêmico</span>
    <span>Versão MVP</span>
</footer>

    </body>
    </html>
""", lotes=lotes, erro=erro, registros_ovos=registros_ovos,
     movimentacoes=consultar_historico_movimentacoes())

# EDITAR LOTE
@app.route("/lotes/editar/<int:lote_id>", methods=["GET", "POST"])
def editar_lote(lote_id):

    usuario_id = session["usuario_id"]
    conexao = conectar_banco()
    erro = None

    try:
        # Buscar o lote no banco
        lote = conexao.execute(
            "SELECT * FROM lotes WHERE id = ? AND usuario_id = ?",
            (lote_id, usuario_id)
        ).fetchone()

        if lote is None:
            return "Lote não encontrado.", 404

        # Salvar as alterações
        if request.method == "POST":

            codigo = request.form.get("codigo", "").strip().upper()
            tipo_ave = request.form.get("tipo_ave", "").strip()
            quantidade = request.form.get("quantidade", "").strip()
            data_entrada = request.form.get("data_entrada", "").strip()
            situacao = request.form.get("situacao", "").strip()

            try:
                quantidade = int(quantidade)
                date.fromisoformat(data_entrada)

                if not codigo or not tipo_ave or quantidade < 0:
                    raise ValueError()

                if situacao not in ("Ativo", "Inativo"):
                    raise ValueError()

                conexao.execute("""
                    UPDATE lotes
                    SET codigo = ?,
                        tipo_ave = ?,
                        quantidade = ?,
                        data_entrada = ?,
                        situacao = ?
                    WHERE id = ? AND usuario_id = ?
                """, (
                    codigo,
                    tipo_ave,
                    quantidade,
                    data_entrada,
                    situacao,
                    lote_id,
                    usuario_id
                ))

                conexao.commit()

                return redirect(url_for("listar_lotes"))

            except (ValueError, sqlite3.IntegrityError):
                erro = "Verifique os dados. O código do lote deve ser único."

        return render_template_string("""
        <!DOCTYPE html>
        <html lang="pt-br">

        <head>
            <meta charset="UTF-8">
            <title>Editar lote — AviData</title>

            <style>
                body {
                    font-family: Arial, sans-serif;
                    background: #F6F3EB;
                    color: #303630;
                    padding: 40px;
                }

                h1 {
                    color: #24543D;
                }

                form {
                    background: white;
                    padding: 30px;
                    border-radius: 10px;
                    max-width: 500px;
                }

                label {
                    display: block;
                    margin-top: 15px;
                }

                input, select {
                    display: block;
                    width: 100%;
                    box-sizing: border-box;
                    padding: 12px;
                    margin-top: 5px;
                    border: 1px solid #B8CEB8;
                    border-radius: 6px;
                }

                button {
                    background: #3F7854;
                    color: white;
                    border: none;
                    padding: 12px 24px;
                    border-radius: 8px;
                    margin-top: 20px;
                    cursor: pointer;
                }

                .erro {
                    color: #A52A2A;
                }


            </style>
        </head>

        <body>

            <h1>Editar lote</h1>

            {% if erro %}
                <p class="erro">{{ erro }}</p>
            {% endif %}

            <form method="POST">

                <label>Código do lote</label>
                <input
                    type="text"
                    name="codigo"
                    value="{{ lote.codigo }}"
                    required
                >

                <label>Tipo de ave</label>
                <input
                    type="text"
                    name="tipo_ave"
                    value="{{ lote.tipo_ave }}"
                    required
                >

                <label>Quantidade</label>
                <input
                    type="number"
                    name="quantidade"
                    value="{{ lote.quantidade }}"
                    min="0"
                    required
                >

                <label>Data de entrada</label>
                <input
                    type="date"
                    name="data_entrada"
                    value="{{ lote.data_entrada }}"
                    required
                >

                <label>Situação</label>
                <select name="situacao">
                    <option value="Ativo"
                        {% if lote.situacao == "Ativo" %}selected{% endif %}>
                        Ativo
                    </option>

                    <option value="Inativo"
                        {% if lote.situacao == "Inativo" %}selected{% endif %}>
                        Inativo
                    </option>
                </select>

                <button type="submit">
                    Salvar alterações
                </button>

            </form>

            <p>
                <a href="{{ url_for('listar_lotes') }}">
                    Voltar para Minhas Aves
                </a>
            </p>

        </body>
        </html>
        """, lote=lote, erro=erro)

    finally:
        conexao.close()
# EXCLUIR LOTE
@app.route("/lotes/excluir/<int:lote_id>", methods=["POST"])
def excluir_lote(lote_id):

    usuario_id = session["usuario_id"]
    conexao = conectar_banco()

    try:
        conexao.execute(
            "DELETE FROM lotes WHERE id = ? AND usuario_id = ?",
            (lote_id, usuario_id)
        )

        conexao.commit()

    finally:
        conexao.close()

    return redirect(url_for("listar_lotes"))

   # SALVAR REGISTRO DE OVOS
@app.route("/ovos", methods=["POST"])
def registrar_ovos():

    usuario_id = session["usuario_id"]

    try:
        lote_id = int(request.form.get("lote_id", ""))
        quantidade = int(request.form.get("quantidade", ""))
        data_coleta = request.form.get("data_coleta", "")
        observacoes = request.form.get("observacoes", "").strip()

        date.fromisoformat(data_coleta)

        if quantidade < 0:
            raise ValueError()

        conexao = conectar_banco()

        try:
            lote = conexao.execute(
                "SELECT id FROM lotes WHERE id = ? AND usuario_id = ?",
                (lote_id, usuario_id)
            ).fetchone()

            if lote is None:
                raise ValueError()

            conexao.execute("""
                INSERT INTO registros_ovos
                (lote_id, data_coleta, quantidade, observacoes, usuario_id)
                VALUES (?, ?, ?, ?, ?)
            """, (
                lote_id,
                data_coleta,
                quantidade,
                observacoes,
                usuario_id
            ))

            conexao.commit()

        finally:
            conexao.close()

    except (ValueError, sqlite3.IntegrityError):
        return redirect(
            url_for(
                "listar_lotes",
                erro_ovos="Verifique os dados do registro."
            ) + "#registro-ovos"
        )

    return redirect(
        url_for("listar_lotes") + "#registro-ovos"
    )

# EXCLUIR REGISTRO DE OVOS

@app.route("/ovos/excluir/<int:registro_id>", methods=["POST"])
def excluir_ovos(registro_id):

    if not session.get("usuario_id"):
        return redirect(url_for("login"))

    usuario_id = session["usuario_id"]
    conexao = conectar_banco()

    try:
        conexao.execute(
            "DELETE FROM registros_ovos WHERE id = ? AND usuario_id = ?",
            (registro_id, usuario_id)
        )

        conexao.commit()

    finally:
        conexao.close()

    return redirect(
        url_for("listar_lotes") + "#registro-ovos"
    )

# ==========================================
# EDITAR REGISTRO DE OVOS
# ==========================================

@app.route("/ovos/editar/<int:registro_id>", methods=["GET", "POST"])
def editar_ovos(registro_id):
    usuario_id = session["usuario_id"]

    if not session.get("usuario_id"):
        return redirect(url_for("login"))

    conexao = conectar_banco()

    try:
        registro = conexao.execute(
            "SELECT * FROM registros_ovos WHERE id = ? AND usuario_id = ?",
            (registro_id, usuario_id)
        ).fetchone()

        if registro is None:
            return "Registro de ovos não encontrado.", 404

        erro = None

        if request.method == "POST":

            try:
                lote_id = int(request.form.get("lote_id", ""))
                quantidade = int(request.form.get("quantidade", ""))
                data_coleta = request.form.get("data_coleta", "")
                observacoes = request.form.get("observacoes", "").strip()

                date.fromisoformat(data_coleta)

                if quantidade < 0:
                    raise ValueError()

                lote = conexao.execute(
                    "SELECT id FROM lotes WHERE id = ? AND usuario_id = ?",
                    (lote_id, usuario_id)
                ).fetchone()

                if lote is None:
                    raise ValueError()

                conexao.execute("""
                    UPDATE registros_ovos
                    SET lote_id = ?,
                        data_coleta = ?,
                        quantidade = ?,
                        observacoes = ?
                    WHERE id = ? AND usuario_id = ?
                """, (
                    lote_id,
                    data_coleta,
                    quantidade,
                    observacoes,
                    registro_id,
                    usuario_id
                ))

                conexao.commit()

                return redirect(
                    url_for("listar_lotes") + "#registro-ovos"
                )

            except (ValueError, sqlite3.IntegrityError):
                conexao.rollback()
                erro = "Confira os dados informados."

        lotes = conexao.execute(
            "SELECT id, codigo, tipo_ave FROM lotes WHERE usuario_id = ? ORDER BY codigo",
            (usuario_id,)
        ).fetchall()

        return render_template_string("""
        <!DOCTYPE html>
        <html lang="pt-br">

        <head>
            <meta charset="UTF-8">
            <title>Editar produção de ovos — AviData</title>

            <style>
                body {
                    font-family: Arial, sans-serif;
                    background: #F6F3EB;
                    color: #303630;
                    padding: 40px;
                }

                main {
                    max-width: 600px;
                    margin: auto;
                    background: white;
                    padding: 35px;
                    border-radius: 12px;
                }

                h1 {
                    color: #24543D;
                }

                label {
                    display: block;
                    margin-top: 20px;
                }

                input, select {
                    width: 100%;
                    padding: 12px;
                    margin-top: 8px;
                    box-sizing: border-box;
                    border: 1px solid #B8CEB8;
                    border-radius: 7px;
                }

                button {
                    background: #3F7854;
                    color: white;
                    border: none;
                    padding: 12px 20px;
                    border-radius: 8px;
                    cursor: pointer;
                    margin-top: 25px;
                }

                a {
                    color: #24543D;
                    margin-left: 20px;
                }

                .erro {
                    color: #A12A27;
                }
            </style>
        </head>

        <body>

            <main>
                <h1>Editar produção de ovos</h1>

                {% if erro %}
                    <p class="erro">{{ erro }}</p>
                {% endif %}

                <form method="POST">

                    <label>Lote</label>

                    <select name="lote_id" required>
                        {% for lote in lotes %}
                        <option value="{{ lote.id }}"
                            {% if lote.id == registro.lote_id %}
                                selected
                            {% endif %}
                        >
                            {{ lote.codigo }} - {{ lote.tipo_ave }}
                        </option>
                        {% endfor %}
                    </select>

                    <label>Data da coleta</label>

                    <input
                        type="date"
                        name="data_coleta"
                        value="{{ registro.data_coleta }}"
                        required
                    >

                    <label>Quantidade de ovos</label>

                    <input
                        type="number"
                        name="quantidade"
                        value="{{ registro.quantidade }}"
                        min="0"
                        required
                    >

                    <label>Observações</label>

                    <input
                        type="text"
                        name="observacoes"
                        value="{{ registro.observacoes or '' }}"
                    >

                    <button type="submit">
                        Salvar alterações
                    </button>

                    <a href="{{ url_for('listar_lotes') }}#registro-ovos">
                        Cancelar
                    </a>

                </form>
            </main>

        </body>
        </html>
        """, registro=registro, lotes=lotes, erro=erro)

    finally:
        conexao.close()

# ==========================================
# CRIAR TABELA DE USUÁRIOS
# ==========================================

def criar_tabela_usuarios():

    conexao = conectar_banco()

    try:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                senha_hash TEXT NOT NULL,
                criado_em TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conexao.commit()

    finally:
        conexao.close()



# ==========================================
# LOGIN — AVIDATA
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    erro = None

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")

        conexao = conectar_banco()

        try:
            usuario = conexao.execute(
                "SELECT * FROM usuarios WHERE email = ?",
                (email,)
            ).fetchone()
        finally:
            conexao.close()

        if usuario and check_password_hash(
            usuario["senha_hash"], senha
        ):
            session.clear()

            session.permanent = True   


            session["usuario_id"] = usuario["id"]
            session["usuario_nome"] = usuario["nome"]

            return redirect(url_for("inicio"))

        erro = "E-mail ou senha incorretos."

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="pt-br">

    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">

        <title>Login — AviData</title>

        <style>
            * {
                box-sizing: border-box;
            }

            body {
                margin: 0;
                min-height: 100vh;
                display: flex;
                flex-direction: column;
                font-family: Arial, sans-serif;
                background: #F6F3EB;
                color: #303630;
            }

            main {
                flex: 1;
                display: flex;
            }

            .esquerda {
                width: 45%;
                background: #24543D;
                color: white;
                padding: 60px;
                display: flex;
                flex-direction: column;
                justify-content: center;
            }

            .esquerda h1 {
                font-size: 52px;
            }

            .esquerda p {
                color: #DCE9D8;
                font-size: 18px;
                line-height: 1.6;
            }

            .direita {
                width: 55%;
                padding: 40px;
                display: flex;
                justify-content: center;
                align-items: center;
            }

            .formulario {
                width: 100%;
                max-width: 400px;
            }

            h2 {
                color: #24543D;
                font-size: 30px;
            }

            label {
                display: block;
                margin: 15px 0 8px;
            }

            input {
                width: 100%;
                padding: 13px;
                border: 1px solid #B8CEB8;
                border-radius: 7px;
            }

            input::placeholder {
                color: #8A958B;
            }

            button {
                width: 100%;
                background: #3F7854;
                color: white;
                padding: 14px;
                border: none;
                border-radius: 8px;
                margin-top: 25px;
                cursor: pointer;
            }

            .erro {
                color: #A52A2A;
            }

            .rodape {
                padding: 20px 40px;
                border-top: 1px solid #DDE4D9;
                display: flex;
                justify-content: space-between;
                font-size: 13px;
                color: #778177;
            }

            @media (max-width: 768px) {
                main {
                    flex-direction: column;
                }

                .esquerda, .direita {
                    width: 100%;
                    padding: 30px;
                }
            }

/* CAMPO DE SENHA COM OLHINHO */

.campo-senha {
    position: relative;
    width: 100%;
}

.campo-senha input {
    width: 100%;
    padding-right: 55px;
    box-sizing: border-box;
}

.campo-senha .olho-senha {
    position: absolute;
    right: 7px;
    top: 50%;
    transform: translateY(-50%);

    width: 40px;
    height: 40px;

    margin: 0;
    padding: 0;

    background: transparent;
    color: #24543D;
    border: none;
    border-radius: 6px;

    font-size: 22px;
    cursor: pointer;
}

.campo-senha .olho-senha:hover {
    background: #DCE9D8;
}

        </style>
    </head>

    <body>

        <main>

            <div class="esquerda">
                <h1>AviData</h1>

                <p>Gestão inteligente de pequenos criatórios.</p>

                <p>
                    Acompanhe seu plantel, sua produção
                    e seus resultados.
                </p>
            </div>

            <div class="direita">

                <div class="formulario">

                    <h2>Entrar</h2>

                    <p>Acesse sua conta no AviData.</p>

                    {% if erro %}
                        <p class="erro">{{ erro }}</p>
                    {% endif %}

                    <form method="POST">

                        <label>E-mail</label>
                        <input
                            type="email"
                            name="email"
                            placeholder="Digite seu e-mail"
                            required
                        >

                        <label>Senha</label>
                        <input
                            type="password"
                            name="senha"
                            placeholder="Digite sua senha"
                            required
                        >

                        <button type="submit">
                            Entrar
                        </button>

                    </form>

                    <p>
    Ainda não tem uma conta?
    <a href="{{ url_for('cadastro') }}">
        Criar conta
    </a>
</p>

                </div>

            </div>

        </main>

        <footer class="rodape">

            <span>
                © 2026 AviData · Protótipo acadêmico
            </span>

            <span>Versão MVP</span>

        </footer>

        
<script>
document.querySelectorAll('input[type="password"]').forEach(function(campo) {

    const caixa = document.createElement("div");
    caixa.className = "campo-senha";

    campo.before(caixa);
    caixa.appendChild(campo);

    const botao = document.createElement("button");

    botao.type = "button";
    botao.className = "olho-senha";
    botao.textContent = "👁";
    botao.setAttribute("aria-label", "Mostrar senha");
    botao.setAttribute("aria-pressed", "false");

    botao.addEventListener("click", function() {

        const mostrar = campo.type === "password";

        campo.type = mostrar ? "text" : "password";

        botao.setAttribute(
            "aria-label",
            mostrar ? "Ocultar senha" : "Mostrar senha"
        );

        botao.setAttribute("aria-pressed", String(mostrar));

    });

    caixa.appendChild(botao);

});
</script>

    </body>
    </html>
    """, erro=erro)

# ==========================================
# CADASTRO DE USUÁRIO — AVIDATA
# ==========================================

@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():

    erro = None
    nome = ""
    email = ""

    if request.method == "POST":

        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        confirmar_senha = request.form.get("confirmar_senha", "")

        if not nome or not email or not senha:
            erro = "Preencha todos os campos."

        elif "@" not in email or "." not in email.split("@")[-1]:
            erro = "Informe um e-mail válido."

        elif len(senha) < 8:
            erro = "A senha deve ter pelo menos 8 caracteres."

        elif senha != confirmar_senha:
            erro = "As senhas não coincidem."

        else:

            conexao = conectar_banco()

            try:
                conexao.execute("""
                    INSERT INTO usuarios
                    (nome, email, senha_hash)
                    VALUES (?, ?, ?)
                """, (
                    nome,
                    email,
                    generate_password_hash(senha)
                ))

                conexao.commit()

                return redirect(url_for("login"))

            except sqlite3.IntegrityError:
                erro = "Este e-mail já está cadastrado."

            finally:
                conexao.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="pt-br">

    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">

        <title>Cadastro — AviData</title>

        <style>

            * {
                box-sizing: border-box;
            }

            body {
                margin: 0;
                min-height: 100vh;
                display: flex;
                flex-direction: column;
                font-family: Arial, sans-serif;
                background: #F6F3EB;
                color: #303630;
            }

            main {
                flex: 1;
                display: flex;
            }

            .esquerda {
                width: 45%;
                background: #24543D;
                color: white;
                padding: 60px;
                display: flex;
                flex-direction: column;
                justify-content: center;
            }

            .esquerda h1 {
                font-size: 52px;
            }

            .esquerda p {
                color: #DCE9D8;
                font-size: 18px;
                line-height: 1.6;
            }

            .direita {
                width: 55%;
                padding: 40px;
                display: flex;
                justify-content: center;
                align-items: center;
            }

            .formulario {
                width: 100%;
                max-width: 400px;
            }

            h2 {
                color: #24543D;
                font-size: 30px;
            }

            label {
                display: block;
                margin: 15px 0 8px;
            }

            input {
                width: 100%;
                padding: 13px;
                border: 1px solid #B8CEB8;
                border-radius: 7px;
            }

            input::placeholder {
                color: #8A958B;
            }

            button {
                width: 100%;
                background: #3F7854;
                color: white;
                padding: 14px;
                border: none;
                border-radius: 8px;
                margin-top: 25px;
                cursor: pointer;
            }

            a {
                color: #3F7854;
            }

            .erro {
                color: #A52A2A;
            }

            .rodape {
                padding: 20px 40px;
                border-top: 1px solid #DDE4D9;
                display: flex;
                justify-content: space-between;
                font-size: 13px;
                color: #778177;
            }

            @media (max-width: 768px) {
                main {
                    flex-direction: column;
                }

                .esquerda, .direita {
                    width: 100%;
                    padding: 30px;
                }

                .rodape {
                    flex-wrap: wrap;
                    gap: 12px;
                }
            }

            
/* OLHINHO DOS CAMPOS DE SENHA — CADASTRO */

.formulario .campo-senha {
    position: relative;
    width: 100%;
}

.formulario .campo-senha input {
    width: 100%;
    padding-right: 55px;
    box-sizing: border-box;
}

.formulario .campo-senha button.olho-senha {
    position: absolute;
    top: 50%;
    right: 8px;
    transform: translateY(-50%);

    width: 40px !important;
    height: 40px !important;

    margin: 0 !important;
    padding: 0 !important;

    display: flex;
    align-items: center;
    justify-content: center;

    background: transparent !important;
    color: #24543D !important;

    border: none !important;
    box-shadow: none;

    font-size: 22px;
    cursor: pointer;
}

.formulario .campo-senha button.olho-senha:hover {
    background: #DCE9D8 !important;
}

        </style>
    </head>

    <body>

        <main>

            <div class="esquerda">

                <h1>AviData</h1>

                <p>Gestão inteligente de pequenos criatórios.</p>

                <p>
                    Acompanhe seu plantel, sua produção
                    e seus resultados.
                </p>

            </div>

            <div class="direita">

                <div class="formulario">

                    <h2>Criar conta</h2>

                    <p>Cadastre-se para utilizar o AviData.</p>

                    {% if erro %}
                        <p class="erro">{{ erro }}</p>
                    {% endif %}

                    <form method="POST" autocomplete="off">

                        <label>Nome completo</label>
                        <input
                            type="text"
                            name="nome"
                            placeholder="Digite seu nome"
                            value="{{ nome }}"
                            required
                        >

                        <label>E-mail</label>
                        <input
                            type="email"
                            name="email"
                            placeholder="Digite seu e-mail"
                            value="{{ email }}"
autocomplete="off"
                            required
                        >

                        <label>Senha</label>
                        <input
                            type="password"
                            name="senha"
                            placeholder="Mínimo de 8 caracteres"
                            minlength="8"
    autocomplete="new-password"
                            required
                        >
                        <label>Confirmar senha</label>
                        <input
                            type="password"
                            name="confirmar_senha"
                            placeholder="Repita sua senha"
                            autocomplete="new-password"
                            required
                        >

                        <button type="submit">
                            Criar conta
                        </button>

                    </form>

                    <p>
                        Já possui uma conta?
                        <a href="{{ url_for('login') }}">
                            Entrar
                        </a>
                    </p>

                </div>

            </div>

        </main>

        <footer class="rodape">

            <span>
                © 2026 AviData · Protótipo acadêmico
            </span>

            <span>Versão MVP</span>

        </footer>

        
<script>
document.querySelectorAll('input[type="password"]').forEach(function(campo) {

    const caixa = document.createElement("div");
    caixa.className = "campo-senha";

    campo.before(caixa);
    caixa.appendChild(campo);

    const botao = document.createElement("button");

    botao.type = "button";
    botao.className = "olho-senha";
    botao.textContent = "👁";
    botao.setAttribute("aria-label", "Mostrar senha");
    botao.setAttribute("aria-pressed", "false");

    botao.addEventListener("click", function() {

        const mostrar = campo.type === "password";

        campo.type = mostrar ? "text" : "password";

        botao.setAttribute(
            "aria-label",
            mostrar ? "Ocultar senha" : "Mostrar senha"
        );

        botao.setAttribute("aria-pressed", String(mostrar));

    });

    caixa.appendChild(botao);

});
</script>

    </body>
    </html>
    """, erro=erro, nome=nome, email=email)

# ==========================================
# PROTEÇÃO DAS PÁGINAS — AVIDATA
# ==========================================

@app.before_request
def verificar_autenticacao():

    paginas_publicas = ("login", "cadastro", "static")

    if request.endpoint in paginas_publicas:
        return None

    if "usuario_id" not in session:
        return redirect(url_for("login"))

    return None


# ==========================================
# SAIR DO SISTEMA
# ==========================================

@app.route("/sair", methods=["POST"])
def sair():

    session.clear()

    return redirect(url_for("login"))

# ==========================================
# MOVIMENTAÇÕES DO PLANTEL — AVIDATA
# ==========================================

def criar_tabela_movimentacoes():

    conexao = conectar_banco()

    try:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS movimentacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lote_id INTEGER NOT NULL,
                data_movimentacao TEXT NOT NULL,
                tipo TEXT NOT NULL
                    CHECK(tipo IN ('Entrada', 'Saída')),
                quantidade INTEGER NOT NULL
                    CHECK(quantidade > 0),
                motivo TEXT,
                criado_em TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (lote_id) REFERENCES lotes(id)
            )
        """)

        conexao.commit()

    finally:
        conexao.close()

        # ==========================================
# ENTRADAS E SAÍDAS DE AVES — AVIDATA
# ==========================================

@app.route("/movimentacoes", methods=["GET", "POST"])
def pagina_movimentacoes():

    usuario_id = session["usuario_id"]
    erro = None

    # REGISTRAR MOVIMENTAÇÃO
    if request.method == "POST":

        try:
            lote_id = int(request.form.get("lote_id", ""))
            tipo = request.form.get("tipo", "")
            quantidade = int(request.form.get("quantidade", ""))
            data_movimentacao = request.form.get("data_movimentacao", "")
            motivo = request.form.get("motivo", "").strip()

            date.fromisoformat(data_movimentacao)

            if tipo not in ("Entrada", "Saída"):
                raise ValueError("Tipo de movimentação inválido.")

            if quantidade <= 0:
                raise ValueError("A quantidade deve ser maior que zero.")

            if not motivo:
                raise ValueError("Informe o motivo da movimentação.")

            conexao = conectar_banco()

            try:
                if tipo == "Entrada":

                    resultado = conexao.execute("""
                        UPDATE lotes
                        SET quantidade = quantidade + ?
                        WHERE id = ? AND usuario_id = ?
                    """, (quantidade, lote_id, usuario_id))

                else:

                    resultado = conexao.execute("""
                        UPDATE lotes
                        SET quantidade = quantidade - ?
                        WHERE id = ? AND usuario_id = ?
                        AND quantidade >= ?
                    """, (quantidade, lote_id, usuario_id, quantidade))

                if resultado.rowcount == 0:
                    raise ValueError(
                        "Lote inexistente ou quantidade insuficiente."
                    )

                conexao.execute("""
                    INSERT INTO movimentacoes
                    (lote_id, data_movimentacao, tipo, quantidade, motivo, usuario_id)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    lote_id,
                    data_movimentacao,
                    tipo,
                    quantidade,
                    motivo,
                    usuario_id
                ))

                conexao.commit()

            except Exception:
                conexao.rollback()
                raise

            finally:
                conexao.close()

                return redirect(url_for("listar_lotes") + "#movimentacoes")

        except ValueError as e:
            erro = str(e)

    # CONSULTAR LOTES E MOVIMENTAÇÕES
    conexao = conectar_banco()

    try:
        lotes = conexao.execute("""
            SELECT * FROM lotes
            WHERE usuario_id = ?
            ORDER BY codigo
        """, (usuario_id,)).fetchall()

        movimentacoes = conexao.execute("""
            SELECT
                m.id,
                m.data_movimentacao,
                l.codigo,
                m.tipo,
                m.quantidade,
                m.motivo
            FROM movimentacoes m
            JOIN lotes l ON m.lote_id = l.id
            WHERE m.usuario_id = ? AND l.usuario_id = ?
            ORDER BY m.data_movimentacao DESC, m.id DESC
        """, (usuario_id, usuario_id)).fetchall()

    finally:
        conexao.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="pt-br">

    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">

        <title>Entradas e Saídas — AviData</title>

        <style>
            body {
                font-family: Arial, sans-serif;
                background: #F6F3EB;
                color: #303630;
                margin: 0;
                padding: 40px;
                min-height: 100vh;
                box-sizing: border-box;
                display: flex;
                flex-direction: column;
            }

            h1, h2 {
                color: #24543D;
            }

            .formulario {
                background: white;
                padding: 30px;
                border-radius: 10px;
                margin-bottom: 30px;
            }

            input, select {
                padding: 12px;
                margin: 8px;
                border: 1px solid #B8CEB8;
                border-radius: 6px;
            }

            button {
                background: #3F7854;
                color: white;
                padding: 12px 20px;
                border: none;
                border-radius: 8px;
                cursor: pointer;
            }

            table {
                width: 100%;
                border-collapse: collapse;
                background: white;
            }

            th {
                background: #24543D;
                color: white;
                padding: 12px;
            }

            td {
                border: 1px solid #B8CEB8;
                padding: 12px;
            }

            .erro {
                color: #A52A2A;
            }

            .sucesso {
                color: #24543D;
            }

            .rodape {
                margin-top: auto;
                padding: 20px 0;
                border-top: 1px solid #DDE4D9;
                display: flex;
                justify-content: space-between;
                font-size: 13px;
                color: #778177;
            }
        </style>
    </head>

    <body>

        <main>

            <h1>Entradas e Saídas</h1>

            <div class="formulario">

                <h2>Registrar movimentação</h2>

                {% if erro %}
                    <p class="erro">{{ erro }}</p>
                {% endif %}

                {% if salvo %}
                    <p class="sucesso">
                        Movimentação registrada com sucesso!
                    </p>
                {% endif %}

                <form method="POST">

                    <select name="lote_id" required>
                        <option value="">Selecione o lote</option>

                        {% for lote in lotes %}
                            <option value="{{ lote.id }}">
                                {{ lote.codigo }} - {{ lote.tipo_ave }}
                            </option>
                        {% endfor %}
                    </select>

                    <select name="tipo" required>
                        <option value="">Movimentação</option>
                        <option value="Entrada">Entrada</option>
                        <option value="Saída">Saída</option>
                    </select>

                    <input
                        type="date"
                        name="data_movimentacao"
                        required
                    >

                    <input
                        type="number"
                        name="quantidade"
                        placeholder="Quantidade"
                        min="1"
                        required
                    >

                    <input
                        type="text"
                        name="motivo"
                        placeholder="Motivo"
                        required
                    >

                    <button type="submit">
                        Registrar movimentação
                    </button>

                </form>

            </div>

            <h2>Histórico de movimentações</h2>

            <table>
                <tr>
                    <th>Data</th>
                    <th>Lote</th>
                    <th>Movimentação</th>
                    <th>Quantidade</th>
                    <th>Motivo</th>
                    <th>Ações</th>
                </tr>

                {% for mov in movimentacoes %}
                <tr>
                    <td>{{ mov.data_movimentacao }}</td>
                    <td>{{ mov.codigo }}</td>
                    <td>{{ mov.tipo }}</td>
                    <td>{{ mov.quantidade }}</td>
                    <td>{{ mov.motivo }}</td>
                    <td>—</td>
                </tr>
                {% endfor %}
            </table>

            {% if not movimentacoes %}
                <p>Nenhuma movimentação registrada.</p>
            {% endif %}

            <p>
                <p>
    <a href="{{ url_for('listar_lotes') }}">
        ← Voltar para Minhas Aves
    </a>
</p>

<p>
    <a href="{{ url_for('inicio') }}">
        Voltar ao início
    </a>
</p>


        </main>

        <footer class="rodape">
            <span>© 2026 AviData · Protótipo acadêmico</span>
            <span>Versão MVP</span>
        </footer>

    </body>
    </html>
    """,
        lotes=lotes,
        movimentacoes=movimentacoes,
        erro=erro,
        salvo=request.args.get("salvo") == "1"
    )
# ==========================================
# GASTOS — AVIDATA
# ==========================================

def criar_tabela_gastos():

    conexao = conectar_banco()

    try:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS gastos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data_gasto TEXT NOT NULL,
                categoria TEXT NOT NULL,
                descricao TEXT NOT NULL,
                valor_centavos INTEGER NOT NULL
                    CHECK(valor_centavos > 0),
                criado_em TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conexao.commit()

    finally:
        conexao.close()

# ==========================================
# PÁGINA GASTOS — AVIDATA
# ==========================================

def formatar_moeda(valor_centavos):
    reais, centavos = divmod(int(valor_centavos), 100)
    return f"R$ {reais:,}".replace(",", ".") + f",{centavos:02d}"


@app.route("/gastos", methods=["GET", "POST"])
def pagina_gastos():

    usuario_id = session["usuario_id"]
    erro = None

    categorias = [
        "Alimentação",
        "Medicamentos",
        "Equipamentos",
        "Manutenção",
        "Transporte",
        "Aquisição de aves",
        "Outros"
    ]

    # REGISTRAR GASTO
    if request.method == "POST":

        try:
            data_gasto = request.form.get("data_gasto", "").strip()
            categoria = request.form.get("categoria", "").strip()
            descricao = request.form.get("descricao", "").strip()
            valor = request.form.get("valor", "").strip()
            # CAMPOS OPCIONAIS DA DESPESA
            quantidade_texto = request.form.get("quantidade", "").strip()
            unidade_medida = request.form.get("unidade_medida", "").strip()
            valor_unitario_texto = request.form.get("valor_unitario", "").strip()
            fornecedor = request.form.get("fornecedor", "").strip()

            date.fromisoformat(data_gasto)

            if categoria not in categorias:
                raise ValueError("Selecione uma categoria válida.")

            if not descricao:
                raise ValueError("Informe a descrição.")

            # QUANTIDADE - CAMPO OPCIONAL
            quantidade = None

            if quantidade_texto:
                quantidade = Decimal(
                    quantidade_texto.replace(",", ".")
                )

                if not quantidade.is_finite() or quantidade <= 0:
                    raise ValueError(
                        "A quantidade deve ser maior que zero."
                    )

            # VALOR UNITÁRIO - CAMPO OPCIONAL
            valor_unitario = None

            if valor_unitario_texto:
                valor_unitario = Decimal(
                    valor_unitario_texto.replace(",", ".")
                )

                if not valor_unitario.is_finite() or valor_unitario <= 0:
                    raise ValueError(
                        "O valor unitário deve ser maior que zero."
                    )

            # CALCULAR O VALOR TOTAL
            if quantidade is not None and valor_unitario is not None:

                valor_decimal = (
                    quantidade * valor_unitario
                ).quantize(Decimal("0.01"))

            elif valor:

                valor_decimal = Decimal(
                    valor.replace(",", ".")
                )

            else:
                raise ValueError(
                    "Informe o valor total ou preencha "
                    "a quantidade e o valor unitário."
                )

            if not valor_decimal.is_finite() or valor_decimal <= 0:
                raise ValueError("Informe um valor maior que zero.")

            centavos = valor_decimal * 100

            if centavos != centavos.to_integral_value():
                raise ValueError("Utilize no máximo duas casas decimais.")

            valor_centavos = int(centavos)
            # PREPARAR CAMPOS OPCIONAIS

            quantidade_banco = (
                float(quantidade)
                if quantidade is not None
                else None
            )

            valor_unitario_centavos = None

            if valor_unitario is not None:
                centavos_unitario = valor_unitario * 100

                if centavos_unitario != centavos_unitario.to_integral_value():
                    raise ValueError(
                        "O valor unitário deve ter no máximo duas casas decimais."
                    )

                valor_unitario_centavos = int(centavos_unitario)
            conexao = conectar_banco()

            try:
                conexao.execute("""
                    INSERT INTO gastos (
                        data_gasto,
                        categoria,
                        descricao,
                        quantidade,
                        unidade_medida,
                        valor_unitario_centavos,
                        valor_centavos,
                        fornecedor,
                        usuario_id
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    data_gasto,
                    categoria,
                    descricao,
                    quantidade_banco,
                    unidade_medida or None,
                    valor_unitario_centavos,
                    valor_centavos,
                    fornecedor or None,
                    usuario_id
                ))
                conexao.commit()

            finally:
                conexao.close()

            return redirect(url_for("pagina_gastos", salvo=1))

        except (ValueError, InvalidOperation) as e:
            erro = str(e) or "Verifique os dados informados."

    # CONSULTAR GASTOS
    conexao = conectar_banco()

    try:
        registros = conexao.execute("""
            SELECT *
            FROM gastos
            WHERE usuario_id = ?
            ORDER BY data_gasto DESC, id DESC
        """, (usuario_id,)).fetchall()

        total = conexao.execute("""
            SELECT COALESCE(SUM(valor_centavos), 0)
            FROM gastos
            WHERE usuario_id = ?
        """, (usuario_id,)).fetchone()[0]

    finally:
        conexao.close()

    gastos = []

    for registro in registros:
        gasto = dict(registro)

        gasto["valor_formatado"] = formatar_moeda(
            gasto["valor_centavos"]
        )

        gastos.append(gasto)

    total_formatado = formatar_moeda(total)

    # ==========================================
    # DASHBOARD FINANCEIRO — AVIDATA
    # ==========================================

    # Gastos do mês atual
    mes_atual = date.today().strftime("%Y-%m")

    total_mes = sum(
        gasto["valor_centavos"]
        for gasto in gastos
        if gasto["data_gasto"].startswith(mes_atual)
    )

    gastos_mes_formatado = formatar_moeda(total_mes)

    # Quantidade de despesas cadastradas
    quantidade_despesas = len(gastos)

    # Gastos por categoria
    gastos_por_categoria = {}

    for gasto in gastos:
        categoria = gasto["categoria"]
        valor = gasto["valor_centavos"]

        gastos_por_categoria[categoria] = (
            gastos_por_categoria.get(categoria, 0) + valor
        )

    # Categoria com maior gasto
    categoria_maior_gasto = max(
        gastos_por_categoria,
        key=gastos_por_categoria.get,
        default="Nenhuma"
    )
    # GRÁFICO DE GASTOS POR CATEGORIA

    maior_valor_categoria = max(
        gastos_por_categoria.values(),
        default=0
    )

    dados_grafico_categorias = []

    for categoria, valor_categoria in sorted(
        gastos_por_categoria.items(),
        key=lambda item: item[1],
        reverse=True
    ):

        percentual = (
            (valor_categoria / maior_valor_categoria) * 100
            if maior_valor_categoria > 0 else 0
        )

        dados_grafico_categorias.append({
            "nome": categoria,
            "valor": formatar_moeda(valor_categoria),
            "percentual": round(percentual, 1)
        })

    # GRÁFICO DE EVOLUÇÃO MENSAL DOS GASTOS

    gastos_por_mes = {}

    for gasto in gastos:
        mes = gasto["data_gasto"][:7]
        valor = gasto["valor_centavos"]

        gastos_por_mes[mes] = gastos_por_mes.get(mes, 0) + valor

    maior_gasto_mensal = max(
        gastos_por_mes.values(),
        default=0
    )

    dados_grafico_mensal = []

    for mes, valor in sorted(gastos_por_mes.items()):
        percentual = (
            (valor / maior_gasto_mensal) * 100
            if maior_gasto_mensal > 0 else 0
        )

        dados_grafico_mensal.append({
            "mes": mes[5:7] + "/" + mes[:4],
            "valor": formatar_moeda(valor),
            "percentual": round(percentual, 1)
        })

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="pt-br">

    <head>
        <meta charset="UTF-8">
        <meta name="viewport"
              content="width=device-width, initial-scale=1.0">

        <title>Gastos — AviData</title>

        <style>

            body {
                font-family: Arial, sans-serif;
                background: #F6F3EB;
                color: #303630;
                margin: 0;
                padding: 40px;
                min-height: 100vh;
                box-sizing: border-box;
                display: flex;
                flex-direction: column;
            }

            main {
                flex: 1;
            }

            h1, h2 {
                color: #24543D;
            }

            .formulario {
                background: white;
                padding: 30px;
                border-radius: 10px;
                margin-bottom: 30px;
            }

            input, select {
                padding: 12px;
                margin: 8px;
                border: 1px solid #B8CEB8;
                border-radius: 6px;
            }

            input::placeholder {
                color: #8A958B;
            }

            button {
                background: #3F7854;
                color: white;
                padding: 12px 20px;
                border: none;
                border-radius: 8px;
                cursor: pointer;
            }

            button:hover {
                background: #24543D;
            }

            table {
                width: 100%;
                background: white;
                border-collapse: collapse;
            }

            th {
                background: #24543D;
                color: white;
                padding: 12px;
            }

            td {
                border: 1px solid #B8CEB8;
                padding: 12px;
            }

            .resumo {
                background: white;
                padding: 25px;
                border-radius: 10px;
                margin-bottom: 30px;
            }

            .resumo h2 {
                margin-top: 0;
            }

            .valor-total {
                font-size: 28px;
                color: #24543D;
                font-weight: bold;
            }

            .erro {
                color: #A52A2A;
            }

            .sucesso {
                color: #24543D;
            }

            .navegacao {
                margin-top: 30px;
            }

            .navegacao a {
                color: #3F7854;
                margin-right: 25px;
            }

            .rodape {
                margin-top: 50px;
                padding: 20px 0;
                border-top: 1px solid #DDE4D9;
                display: flex;
                justify-content: space-between;
                align-items: center;
                font-size: 13px;
                color: #778177;
            }

            @media (max-width: 768px) {

                body {
                    padding: 20px;
                }

                .formulario input,
                .formulario select {
                    max-width: 100%;
                }

                .rodape {
                    flex-wrap: wrap;
                    gap: 12px;
                }

            }
/* FORMULÁRIO DE GASTOS */

.formulario form.form-gastos {
    display: block;
    width: 100%;
}

/* ORGANIZAÇÃO DOS CAMPOS */

.form-gastos .linha-gastos {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 20px;
    margin-bottom: 22px;
}

/* LINHA COM DOIS CAMPOS */

.form-gastos .linha-gastos.duas-colunas {
    grid-template-columns: repeat(2, minmax(0, 1fr));
}

/* CAMPOS INDIVIDUAIS */

.form-gastos .campo-gasto {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-width: 0;
}

/* NOMES DOS CAMPOS */

.form-gastos .campo-gasto label {
    font-size: 15px;
    font-weight: 600;
    color: #303630;
}

/* CAIXAS DE PREENCHIMENTO */

.form-gastos .campo-gasto input,
.form-gastos .campo-gasto select {
    width: 100%;
    max-width: none;
    min-width: 0;
    box-sizing: border-box;
    margin: 0;
    padding: 12px;
    border: 1px solid #B8CEB8;
    border-radius: 6px;
    font-size: 16px;
}

/* BOTÃO */

.form-gastos .acoes-gastos {
    margin-top: 20px;
}

/* ADAPTAÇÃO PARA TELAS PEQUENAS */

@media (max-width: 700px) {

    .form-gastos .linha-gastos,
    .form-gastos .linha-gastos.duas-colunas {
        grid-template-columns: 1fr;
    }

}

/* DASHBOARD FINANCEIRO */

.painel-financeiro {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 20px;
    margin-bottom: 30px;
}

.painel-financeiro .resumo {
    margin-bottom: 0;
    min-width: 0;
}

.painel-financeiro h3 {
    color: #24543D;
    font-size: 18px;
    margin-top: 0;
}

.categoria-destaque {
    color: #24543D;
    font-size: 22px;
    font-weight: bold;
    overflow-wrap: anywhere;
}

/* TELAS MENORES */

@media (max-width: 950px) {
    .painel-financeiro {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

@media (max-width: 600px) {
    .painel-financeiro {
        grid-template-columns: 1fr;
    }
}
/* CARTÃO DO RESUMO FINANCEIRO */

.bloco-resumo-financeiro {
    background: #FFFFFF;
    padding: 30px;
    border-radius: 10px;
    margin-top: 30px;
    margin-bottom: 30px;
}

.bloco-resumo-financeiro h2 {
    margin-top: 0;
    margin-bottom: 25px;
}
/* GRÁFICO DE GASTOS POR CATEGORIA */

.grafico-categorias {
    background: #FFFFFF;
    padding: 30px;
    border-radius: 10px;
    margin-top: 30px;
    margin-bottom: 30px;
}

.grafico-categorias h2 {
    color: #24543D;
    margin-top: 0;
    margin-bottom: 30px;
}

.grafico-item {
    margin-bottom: 25px;
}

.grafico-texto {
    display: flex;
    justify-content: space-between;
    gap: 15px;
    margin-bottom: 10px;
    font-size: 16px;
    color: #303630;
}

.grafico-trilho {
    width: 100%;
    height: 22px;
    background: #DCE9D8;
    border-radius: 6px;
    overflow: hidden;
}

.grafico-barra {
    height: 100%;
    background: #3F7854;
    border-radius: 6px;
}

/* TELAS PEQUENAS */

@media (max-width: 600px) {
    .grafico-texto {
        flex-direction: column;
        gap: 5px;
    }
}

/* CARTÃO DO GRÁFICO MENSAL */

.grafico-mensal {
    background: #FFFFFF;
    padding: 30px;
    border-radius: 10px;
    margin-top: 30px;
    margin-bottom: 30px;
}

.grafico-mensal h2 {
    color: #24543D;
    margin-top: 0;
    margin-bottom: 30px;
}


.menu-lateral {
    position: fixed;
    top: 0;
    left: 0;
    width: 240px;
    height: 100vh;
    background: #24543D;
    padding: 35px 20px;
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
}

.menu-lateral h2 {
    color: #FFFFFF;
    font-size: 30px;
    margin: 0 0 35px;
}

.menu-lateral nav {
    display: flex;
    flex-direction: column;
    gap: 12px;
}

.menu-lateral a {
    color: #DCE9D8;
    text-decoration: none;
    padding: 14px;
    border-radius: 8px;
    font-size: 16px;
}

.menu-lateral a:hover,
.menu-lateral a.ativo {
    background: #3F7854;
    color: #FFFFFF;
}

.menu-lateral form {
    margin-top: auto;
}

.menu-lateral button {
    background: transparent;
    color: #FFFFFF;
    border: 1px solid #DCE9D8;
    padding: 12px;
    border-radius: 8px;
    cursor: pointer;
    width: 100%;
}

/* ESPAÇO PARA O MENU LATERAL */

body {
    margin: 0;
    padding-left: 285px;
}

@media (max-width: 750px) {
    body {
        padding: 20px;
    }

    .menu-lateral {
        position: static;
        width: auto;
        height: auto;
        margin: -20px -20px 24px;
    }

    .menu-lateral form {
        margin-top: 20px;
    }
}


/* BOTÕES EDITAR E EXCLUIR — GASTOS */

.tabela-gastos td:last-child {
    width: 1%;
    white-space: nowrap;
}

.tabela-gastos td:last-child a,
.tabela-gastos td:last-child button {
    display: inline-flex;
    align-items: center;
    justify-content: center;

    min-width: 85px;
    height: 36px;
    padding: 0 12px;

    box-sizing: border-box;
    border-radius: 8px;
    border: 1px solid;

    font-family: Arial, sans-serif;
    font-size: 14px;
    font-weight: 600;
    text-decoration: none;

    cursor: pointer;
    vertical-align: middle;
}

/* EDITAR */

.tabela-gastos td:last-child a {
    background: #E8F0EA;
    color: #24543D;
    border-color: #B8CEB8;
}

/* EXCLUIR */

.tabela-gastos td:last-child button {
    background: #FBE8E7;
    color: #A12A27;
    border-color: #E5B5B2;
}

/* ESPAÇAMENTO ENTRE BOTÕES */

.tabela-gastos td:last-child form {
    display: inline-block;
    vertical-align: middle;
    margin: 0 0 0 12px;
    padding: 0;
    background: transparent;
    border: none;
}


/* ALINHAMENTO DOS INDICADORES FINANCEIROS */

.painel-financeiro .resumo {
    display: flex;
    flex-direction: column;
    min-width: 0;
}

.painel-financeiro .resumo h3 {
    min-height: 50px;
    margin: 0 0 12px;
    line-height: 1.4;
}

.painel-financeiro .resumo p {
    margin: 0;
    line-height: 1.3;
}


/* ==========================================
   GRÁFICO COLORIDO — GASTOS POR CATEGORIA
   ========================================== */

/* Organização das categorias */

.grafico-categorias .grafico-item {
    margin-bottom: 24px;
}

/* Nome da categoria e valor */

.grafico-categorias .grafico-texto {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 15px;
    font-size: 15px;
    font-weight: 600;
    margin-bottom: 10px;
    color: #303630;
}

/* Fundo das barras */

.grafico-categorias .grafico-trilho {
    width: 100%;
    height: 28px;
    background: #EDECF2;
    border-radius: 10px;
    overflow: hidden;
}

/* Barras coloridas */

.grafico-categorias .grafico-barra {
    height: 100%;
    border-radius: 10px;
    transition: width 0.4s ease;
}

/* PRIMEIRA CATEGORIA — ROXO */

.grafico-categorias .grafico-item:nth-of-type(4n + 1) .grafico-barra {
    background: linear-gradient(90deg, #673DE6, #9565F1);
}

/* SEGUNDA CATEGORIA — AZUL */

.grafico-categorias .grafico-item:nth-of-type(4n + 2) .grafico-barra {
    background: linear-gradient(90deg, #2577D6, #42A9E8);
}

/* TERCEIRA CATEGORIA — LARANJA */

.grafico-categorias .grafico-item:nth-of-type(4n + 3) .grafico-barra {
    background: linear-gradient(90deg, #E87A35, #F5AE58);
}

/* QUARTA CATEGORIA — ROSA */

.grafico-categorias .grafico-item:nth-of-type(4n + 4) .grafico-barra {
    background: linear-gradient(90deg, #CC3F87, #F078AE);
}

/* Destaque ao passar o mouse */

.grafico-categorias .grafico-barra:hover {
    filter: brightness(1.12);
}


/* ==========================================
   GASTOS POR CATEGORIA — COLUNAS VERTICAIS
========================================== */

.grafico-categorias {
    display: block !important;
}

/* Área que organiza as colunas */

.grafico-categorias .categorias-em-colunas {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 16px;
    align-items: end;
    margin-top: 30px;
}

/* Cada categoria */

.grafico-categorias .categoria-coluna {
    display: grid;
    grid-template-rows: 30px 220px 50px;
    justify-items: center;
    align-items: end;
    min-width: 0;
}
/* Valor acima da coluna */

.grafico-categorias .categoria-pista {
    display: flex;
    align-items: flex-end;
    justify-content: center;

    width: 100%;
    height: 220px;

    background: transparent;
    border-bottom: 2px solid #DDE4E9;
    border-radius: 0;
    overflow: visible;
}
/* Preenchimento vertical */

.grafico-categorias .categoria-barra {
    width: 55px;
    max-width: 80%;
    border-radius: 8px 8px 0 0;
}
/* Nome abaixo da coluna */

.grafico-categorias .categoria-nome {
    align-self: start;
    margin-top: 10px;
    text-align: center;
    font-size: 13px;
    font-weight: 600;
    color: #303630;
    overflow-wrap: anywhere;
}
/* CORES DAS COLUNAS */

/* Roxo */
.categoria-coluna:nth-child(4n+1) .categoria-barra {
    background: #7545E8;
}

/* Azul */
.categoria-coluna:nth-child(4n+2) .categoria-barra {
    background: #4397D4;
}

/* Laranja */
.categoria-coluna:nth-child(4n+3) .categoria-barra {
    background: #F08A45;
}

/* Rosa */
.categoria-coluna:nth-child(4n+4) .categoria-barra {
    background: #D44F9C;
}

@media (max-width: 900px) {
    .grafico-categorias .categorias-em-colunas {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

</style>
</head>
<body>

<!-- MENU LATERAL DO AVIDATA -->

<aside class="menu-lateral">

    <h2>AviData</h2>

    <nav>

        <a href="{{ url_for('inicio') }}">
            🏠 Início
        </a>

        <a href="{{ url_for('listar_lotes') }}">
            🐓 Meu Criatório
        </a>

        <a href="{{ url_for('pagina_gastos') }}" class="ativo">
            💰 Gastos
        </a>

    </nav>

    <form action="/sair" method="POST">
        <button type="submit">
            Sair do sistema
        </button>
    </form>

</aside>

        <main>

            <h1>Gastos</h1>

            <div class="formulario">

                <h2>Registrar despesa</h2>

                {% if erro %}
                    <p class="erro">{{ erro }}</p>
                {% endif %}

                {% if salvo %}
                    <p class="sucesso">
                        Despesa registrada com sucesso!
                    </p>
                {% endif %}

<form method="POST" class="form-gastos">

    <!-- PRIMEIRA LINHA -->
    <div class="linha-gastos">

        <div class="campo-gasto">
            <label for="data_gasto">Data da compra</label>
            <input
                type="date"
                id="data_gasto"
                name="data_gasto"
                required
            >
        </div>

        <div class="campo-gasto">
            <label for="categoria">Categoria</label>
            <select id="categoria" name="categoria" required>

                <option value="">Selecione a categoria</option>

                {% for categoria in categorias %}
                    <option value="{{ categoria }}">
                        {{ categoria }}
                    </option>
                {% endfor %}

            </select>
        </div>

        <div class="campo-gasto">
            <label for="descricao">Descrição da despesa</label>
            <input
                type="text"
                id="descricao"
                name="descricao"
                placeholder="Ex.: Ração para galinhas"
                required
            >
        </div>

    </div>


    <!-- SEGUNDA LINHA -->
    <div class="linha-gastos">

        <div class="campo-gasto">
            <label for="quantidade">Quantidade (opcional)</label>
            <input
                type="number"
                id="quantidade"
                name="quantidade"
                placeholder="Ex.: 5"
                min="0.01"
                step="0.01"
            >
        </div>

        <div class="campo-gasto">
            <label for="unidade_medida">
                Unidade de medida (opcional)
            </label>

            <select id="unidade_medida" name="unidade_medida">

                <option value="">Selecione</option>
                <option value="Unidade">Unidade</option>
                <option value="kg">Quilograma (kg)</option>
                <option value="g">Grama (g)</option>
                <option value="L">Litro (L)</option>
                <option value="mL">Mililitro (mL)</option>
                <option value="Saco">Saco</option>
                <option value="Caixa">Caixa</option>
                <option value="Pacote">Pacote</option>
                <option value="Serviço">Serviço</option>

            </select>
        </div>

        <div class="campo-gasto">
            <label for="valor_unitario">
                Valor unitário (R$) — opcional
            </label>

            <input
                type="number"
                id="valor_unitario"
                name="valor_unitario"
                placeholder="Ex.: 120"
                min="0.01"
                step="0.01"
            >
        </div>

    </div>


    <!-- TERCEIRA LINHA -->
    <div class="linha-gastos duas-colunas">

        <div class="campo-gasto">
            <label for="fornecedor">Fornecedor (opcional)</label>
            <input
                type="text"
                id="fornecedor"
                name="fornecedor"
                placeholder="Ex.: Nome da loja"
            >
        </div>

        <div class="campo-gasto">
            <label for="valor">Valor total (R$)</label>
            <input
                type="number"
                id="valor"
                name="valor"
                placeholder="Calculado ou informado manualmente"
                min="0.01"
                step="0.01"
            >
        </div>

    </div>


    <!-- QUARTA LINHA -->
    <div class="acoes-gastos">

        <button type="submit">
            Registrar despesa
        </button>

    </div>

</form>

            </div>

            <div class="resumo">



            <h2>Histórico de gastos</h2>

          <table class="tabela-gastos">

                <tr>
                    <th>Data</th>
                    <th>Categoria</th>
                    <th>Descrição</th>
                    <th>Valor</th>
                    <th>Ações</th>
                </tr>

                {% for gasto in gastos %}

                <tr>
                    <td>{{ gasto.data_gasto[8:10] }}/{{ gasto.data_gasto[5:7] }}/{{ gasto.data_gasto[0:4] }}</td>
                    <td>{{ gasto.categoria }}</td>
                    <td>{{ gasto.descricao }}</td>
<td>{{ gasto.valor_formatado }}</td>

<td>

<a href="{{ url_for('editar_gasto', gasto_id=gasto.id) }}">
    Editar
</a>
    <form
        action="{{ url_for('excluir_gasto', gasto_id=gasto.id) }}"
        method="POST"
        onsubmit="return confirm('Deseja realmente excluir esta despesa?');"
    >
        <button type="submit">
            Excluir
        </button>
    </form>
</td>
                </tr>

                {% endfor %}

            </table>

{% if not gastos %}
    <p>Nenhuma despesa registrada ainda.</p>
{% endif %}

</div>


<div class="linha-graficos-gastos"
     style="display: grid !important;
            grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
            gap: 24px;
            align-items: stretch;">

   <!-- GRÁFICO DE GASTOS POR CATEGORIA -->

<!-- GRÁFICO DE GASTOS POR CATEGORIA -->

<section class="grafico-categorias">

    <h2>Gastos por categoria</h2>

    {% if dados_grafico_categorias %}

    <div class="categorias-em-colunas">

        {% for item in dados_grafico_categorias %}

        <div class="categoria-coluna">

            <span class="categoria-valor">
                {{ item.valor }}
            </span>

            <div class="categoria-pista">

                <div
                    class="categoria-barra"
                    style="height: {{ item.percentual }}%;">
                </div>

            </div>

            <span class="categoria-nome">
                {{ item.nome }}
            </span>

        </div>

        {% endfor %}

    </div>

    {% else %}

        <p>Nenhuma despesa registrada.</p>

    {% endif %}

</section>


<!-- GRÁFICO DE EVOLUÇÃO MENSAL -->

<section class="grafico-mensal">

    <h2>Evolução mensal dos gastos</h2>

    {% if dados_grafico_mensal %}

    <svg viewBox="0 0 600 290"
         style="width: 100%; height: 285px; display: block;"
         role="img"
         aria-label="Evolução mensal dos gastos">

        <defs>
            <linearGradient id="gradiente-gastos"
                            x1="0" y1="0" x2="0" y2="1">

                <stop offset="0%"
                      stop-color="#A995F4"
                      stop-opacity="0.55"/>

                <stop offset="100%"
                      stop-color="#E9E3FF"
                      stop-opacity="0.25"/>

            </linearGradient>
        </defs>

        <!-- LINHAS DE REFERÊNCIA -->

        <line x1="45" y1="140" x2="555" y2="140"
              stroke="#E8E8EE"/>

        <line x1="45" y1="225" x2="555" y2="225"
              stroke="#DDE1E8"/>

        <!-- ÁREA COLORIDA -->

        <polygon
            points="
                {% if dados_grafico_mensal|length > 1 %}70{% else %}300{% endif %},225

                {% for item in dados_grafico_mensal %}
                    {{ 70 + loop.index0 * 460 / (dados_grafico_mensal|length - 1)
                       if dados_grafico_mensal|length > 1 else 300 }},
                    {{ 225 - item.percentual * 1.7 }}
                {% endfor %}

                {% if dados_grafico_mensal|length > 1 %}530{% else %}300{% endif %},225
            "
            fill="url(#gradiente-gastos)"
        />

        <!-- LINHA CONTÍNUA -->

        <polyline
            points="
                {% for item in dados_grafico_mensal %}
                    {{ 70 + loop.index0 * 460 / (dados_grafico_mensal|length - 1)
                       if dados_grafico_mensal|length > 1 else 300 }},
                    {{ 225 - item.percentual * 1.7 }}
                {% endfor %}
            "
            fill="none"
            stroke="#7545E8"
            stroke-width="4"
            stroke-linecap="round"
            stroke-linejoin="round"
        />

        <!-- PONTOS E VALORES -->

        {% for item in dados_grafico_mensal %}

            {% set x = (
                70 + loop.index0 * 460 /
                (dados_grafico_mensal|length - 1)
            ) if dados_grafico_mensal|length > 1 else 300 %}

            {% set y = 225 - item.percentual * 1.7 %}

            <circle cx="{{ x }}"
                    cy="{{ y }}"
                    r="6"
                    fill="#F08A45"
                    stroke="white"
                    stroke-width="2"/>

            <text x="{{ x }}"
                  y="{{ y - 17 }}"
                  text-anchor="middle"
                  fill="#5730A5"
                  font-size="14"
                  font-weight="bold">
                {{ item.valor }}
            </text>

            <text x="{{ x }}"
                  y="255"
                  text-anchor="middle"
                  fill="#606C61"
                  font-size="14">
                {{ item.mes }}
            </text>

        {% endfor %}

    </svg>

    {% else %}

        <p>Nenhuma despesa registrada.</p>

    {% endif %}

</section>

</section>
</div>

<!-- DASHBOARD FINANCEIRO -->

<div class="bloco-resumo-financeiro">

    <h2>Resumo financeiro</h2>

    <section class="painel-financeiro">

    <!-- TOTAL DE DESPESAS -->
    <div class="resumo">
        <h3>Total de despesas</h3>
        <p class="valor-total">
            {{ total_formatado }}
        </p>
    </div>


    <!-- GASTOS DESTE MÊS -->
<div class="resumo">
    <h3>Gastos deste mês</h3>
    <p class="valor-total">
        {{ gastos_mes_formatado }}
    </p>
</div>

<!-- DESPESAS REGISTRADAS -->
<div class="resumo">
    <h3>Despesas registradas</h3>
    <p class="valor-total">
        {{ quantidade_despesas }}
    </p>
</div>

<!-- CATEGORIA COM MAIOR GASTO -->
<div class="resumo">
    <h3>Categoria com maior gasto</h3>
    <p class="categoria-destaque">
        {{ categoria_maior_gasto }}
    </p>
</div>

</section>

</div>


        </main>
            
        <footer class="rodape">

            <span>
                © 2026 AviData · Protótipo acadêmico
            </span>

            <span>
                Versão MVP
            </span>

        </footer>
<script>
    const quantidade = document.getElementById("quantidade");
    const valorUnitario = document.getElementById("valor_unitario");
    const valorTotal = document.getElementById("valor");

    let totalAutomatico = false;

    function calcularTotal() {
        const qtd = Number(quantidade.value);
        const preco = Number(valorUnitario.value);

        if (
            quantidade.value !== "" &&
            valorUnitario.value !== "" &&
            Number.isFinite(qtd) &&
            Number.isFinite(preco) &&
            qtd > 0 &&
            preco > 0
        ) {
            valorTotal.value = (qtd * preco).toFixed(2);
            totalAutomatico = true;
        } else if (totalAutomatico) {
            valorTotal.value = "";
            totalAutomatico = false;
        }
    }

    if (quantidade && valorUnitario && valorTotal) {
        quantidade.addEventListener("input", calcularTotal);
        valorUnitario.addEventListener("input", calcularTotal);

        valorTotal.addEventListener("input", function() {
            totalAutomatico = false;
        });
    }
</script>
    </body>
    </html>
    """,
        gastos=gastos,
        categorias=categorias,
        total_formatado=total_formatado,
        gastos_mes_formatado=gastos_mes_formatado,
        quantidade_despesas=quantidade_despesas,
        categoria_maior_gasto=categoria_maior_gasto,
        dados_grafico_categorias=dados_grafico_categorias,
        dados_grafico_mensal=dados_grafico_mensal,
        erro=erro,
        salvo=request.args.get("salvo") == "1"
    )

# ==========================================
# HISTÓRICO DE MOVIMENTAÇÕES — AVIDATA
# ==========================================

def consultar_historico_movimentacoes():

    usuario_id = session["usuario_id"]
    conexao = conectar_banco()

    try:
        movimentacoes = conexao.execute("""
            SELECT
                m.id,
                m.data_movimentacao,
                l.codigo,
                m.tipo,
                m.quantidade,
                m.motivo
            FROM movimentacoes m
            JOIN lotes l ON m.lote_id = l.id
            WHERE m.usuario_id = ? AND l.usuario_id = ?
            ORDER BY m.data_movimentacao DESC, m.id DESC
        """, (usuario_id, usuario_id)).fetchall()

        return movimentacoes

    finally:
        conexao.close()

        # ==========================================
# EDITAR MOVIMENTAÇÃO — AVIDATA
# ==========================================

@app.route("/movimentacoes/editar/<int:mov_id>", methods=["GET", "POST"])
def editar_movimentacao(mov_id):

    usuario_id = session["usuario_id"]
    conexao = conectar_banco()
    erro = None

    try:
        registro = conexao.execute("""
            SELECT m.*, l.codigo
            FROM movimentacoes m
            JOIN lotes l ON m.lote_id = l.id
            WHERE m.id = ? AND m.usuario_id = ? AND l.usuario_id = ?
        """, (mov_id, usuario_id, usuario_id)).fetchone()

        if registro is None:
            return "Movimentação não encontrada.", 404

        if request.method == "POST":

            try:
                data_movimentacao = request.form.get("data_movimentacao", "")
                tipo = request.form.get("tipo", "")
                quantidade = int(request.form.get("quantidade", ""))
                motivo = request.form.get("motivo", "").strip()

                date.fromisoformat(data_movimentacao)

                if tipo not in ("Entrada", "Saída"):
                    raise ValueError("Movimentação inválida.")

                if quantidade <= 0:
                    raise ValueError("A quantidade deve ser maior que zero.")

                if not motivo:
                    raise ValueError("Informe o motivo.")

                # Iniciar alteração segura no banco
                conexao.execute("BEGIN IMMEDIATE")

                atual = conexao.execute("""
                    SELECT lote_id, tipo, quantidade
                    FROM movimentacoes
                    WHERE id = ? AND usuario_id = ?
                """, (mov_id, usuario_id)).fetchone()

                if atual is None:
                    raise ValueError("Movimentação não encontrada.")

                # Calcular a diferença no estoque
                valor_antigo = (
                    atual["quantidade"]
                    if atual["tipo"] == "Entrada"
                    else -atual["quantidade"]
                )

                valor_novo = (
                    quantidade
                    if tipo == "Entrada"
                    else -quantidade
                )

                diferenca = valor_novo - valor_antigo

                # Atualizar quantidade do lote
                resultado = conexao.execute("""
                    UPDATE lotes
                    SET quantidade = quantidade + ?
                    WHERE id = ? AND usuario_id = ?
                    AND quantidade + ? >= 0
                """, (
                    diferenca,
                    atual["lote_id"],
                    usuario_id,
                    diferenca
                ))

                if resultado.rowcount == 0:
                    raise ValueError(
                        "Não é possível alterar: estoque insuficiente."
                    )

                # Atualizar movimentação
                conexao.execute("""
                    UPDATE movimentacoes
                    SET data_movimentacao = ?,
                        tipo = ?,
                        quantidade = ?,
                        motivo = ?
                    WHERE id = ? AND usuario_id = ?
                """, (
                    data_movimentacao,
                    tipo,
                    quantidade,
                    motivo,
                    mov_id,
                    usuario_id
                ))

                conexao.commit()

                return redirect(
                    url_for("listar_lotes") + "#movimentacoes"
                )

            except (ValueError, sqlite3.Error) as e:
                conexao.rollback()
                erro = str(e)

        return render_template_string("""
        <!DOCTYPE html>
        <html lang="pt-br">

        <head>
            <meta charset="UTF-8">
            <title>Editar movimentação — AviData</title>

            <style>
                body {
                    font-family: Arial, sans-serif;
                    background: #F6F3EB;
                    color: #303630;
                    margin: 0;
                    padding: 40px;
                    min-height: 100vh;
                    box-sizing: border-box;
                    display: flex;
                    flex-direction: column;
                }

                main {
                    flex: 1;
                }

                h1 {
                    color: #24543D;
                }

                form {
                    background: white;
                    padding: 30px;
                    border-radius: 10px;
                    max-width: 500px;
                }

                label {
                    display: block;
                    margin-top: 15px;
                }

                input, select {
                    display: block;
                    width: 100%;
                    box-sizing: border-box;
                    padding: 12px;
                    margin-top: 5px;
                    border: 1px solid #B8CEB8;
                    border-radius: 6px;
                }

                button {
                    background: #3F7854;
                    color: white;
                    border: none;
                    padding: 12px 24px;
                    border-radius: 8px;
                    margin-top: 20px;
                    cursor: pointer;
                }

                .erro {
                    color: #A52A2A;
                }

                .rodape {
                    padding: 20px 0;
                    border-top: 1px solid #DDE4D9;
                    display: flex;
                    justify-content: space-between;
                    font-size: 13px;
                    color: #778177;
                }

/* ALINHAMENTO DO RESUMO FINANCEIRO */

.painel-financeiro {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 20px;
    align-items: start;
}

.painel-financeiro .resumo {
    min-width: 0;
}

.painel-financeiro .resumo h3 {
    min-height: 42px;
    margin: 0 0 12px;
    line-height: 1.4;
}

.painel-financeiro .valor-total,
.painel-financeiro .categoria-destaque {
    margin-top: 0;
    line-height: 1.3;
    font-weight: bold;
}

@media (max-width: 900px) {
    .painel-financeiro {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}
                
            </style>
        </head>

        <body>

            <main>
                <h1>Editar movimentação</h1>

                <p>Lote: {{ registro.codigo }}</p>

                {% if erro %}
                    <p class="erro">{{ erro }}</p>
                {% endif %}

                <form method="POST">

                    <label>Data</label>
                    <input
                        type="date"
                        name="data_movimentacao"
                        value="{{ registro.data_movimentacao }}"
                        required
                    >

                    <label>Movimentação</label>
                    <select name="tipo" required>
                        <option value="Entrada"
                            {% if registro.tipo == "Entrada" %}selected{% endif %}>
                            Entrada
                        </option>

                        <option value="Saída"
                            {% if registro.tipo == "Saída" %}selected{% endif %}>
                            Saída
                        </option>
                    </select>

                    <label>Quantidade</label>
                    <input
                        type="number"
                        name="quantidade"
                        value="{{ registro.quantidade }}"
                        min="1"
                        required
                    >

                    <label>Motivo</label>
                    <input
                        type="text"
                        name="motivo"
                        value="{{ registro.motivo }}"
                        required
                    >

                    <button type="submit">
                        Salvar alterações
                    </button>

                </form>

                <p>
                    <a href="{{ url_for('listar_lotes') }}#movimentacoes">
                        Voltar para Entradas e Saídas
                    </a>
                </p>
            </main>

            <footer class="rodape">
                <span>© 2026 AviData · Protótipo acadêmico</span>
                <span>Versão MVP</span>
            </footer>

        </body>
        </html>
        """, registro=registro, erro=erro)

    finally:
        conexao.close()

        # ==========================================
# EXCLUIR MOVIMENTAÇÃO — AVIDATA
# ==========================================

@app.route("/movimentacoes/excluir/<int:mov_id>", methods=["POST"])
def excluir_movimentacao(mov_id):
    usuario_id = session["usuario_id"]

    conexao = conectar_banco()

    try:
        conexao.execute("BEGIN IMMEDIATE")

        mov = conexao.execute("""
            SELECT lote_id, tipo, quantidade
            FROM movimentacoes
            WHERE id = ? AND usuario_id = ?
        """, (mov_id, usuario_id)).fetchone()

        if mov is None:
            raise ValueError("Movimentação não encontrada.")

        # Reverter o efeito da movimentação no plantel
        if mov["tipo"] == "Entrada":
            diferenca = -mov["quantidade"]
        else:
            diferenca = mov["quantidade"]

        resultado = conexao.execute("""
            UPDATE lotes
            SET quantidade = quantidade + ?
            WHERE id = ? AND usuario_id = ?
            AND quantidade + ? >= 0
        """, (diferenca, mov["lote_id"], usuario_id, diferenca))

        if resultado.rowcount == 0:
            raise ValueError(
                "Não é possível excluir: estoque insuficiente."
            )

        conexao.execute(
            "DELETE FROM movimentacoes WHERE id = ? AND usuario_id = ?",
            (mov_id, usuario_id)
        )

        conexao.commit()

    except (ValueError, sqlite3.Error) as e:
        conexao.rollback()

        return redirect(
            url_for("listar_lotes", erro_movimentacao=str(e))
            + "#movimentacoes"
        )

    finally:
        conexao.close()

    return redirect(
        url_for("listar_lotes") + "#movimentacoes"
    )

# ==========================================
# ATUALIZAR CAMPOS DE GASTOS
# ==========================================

def atualizar_campos_gastos():

    conexao = conectar_banco()

    try:
        colunas = conexao.execute(
            "PRAGMA table_info(gastos)"
        ).fetchall()

        existentes = {coluna["name"] for coluna in colunas}

        novos_campos = {
            "quantidade": "REAL",
            "unidade_medida": "TEXT",
            "valor_unitario_centavos": "INTEGER",
            "fornecedor": "TEXT"
        }

        for campo, tipo in novos_campos.items():
            if campo not in existentes:
                conexao.execute(
                    f"ALTER TABLE gastos ADD COLUMN {campo} {tipo}"
                )

        conexao.commit()

    finally:
        conexao.close()

# ==========================================
# EXCLUIR DESPESA — AVIDATA
# ==========================================

@app.route("/gastos/excluir/<int:gasto_id>", methods=["POST"])
def excluir_gasto(gasto_id):

    usuario_id = session["usuario_id"]
    conexao = conectar_banco()

    try:
        conexao.execute(
            "DELETE FROM gastos WHERE id = ? AND usuario_id = ?",
            (gasto_id, usuario_id)
        )

        conexao.commit()

    finally:
        conexao.close()

    return redirect(url_for("pagina_gastos"))

# ==========================================
# EDITAR DESPESA — AVIDATA
# ==========================================

@app.route("/gastos/editar/<int:gasto_id>", methods=["GET", "POST"])
def editar_gasto(gasto_id):

    usuario_id = session["usuario_id"]
    erro = None

    categorias = [
        "Alimentação",
        "Medicamentos",
        "Equipamentos",
        "Manutenção",
        "Transporte",
        "Aquisição de aves",
        "Outros"
    ]

    conexao = conectar_banco()

    try:
        registro = conexao.execute("""
            SELECT *
            FROM gastos
            WHERE id = ? AND usuario_id = ?
        """, (gasto_id, usuario_id)).fetchone()

        if registro is None:
            return "Despesa não encontrada.", 404

        gasto = dict(registro)

        dados = {
            "data_gasto": gasto["data_gasto"],
            "categoria": gasto["categoria"],
            "descricao": gasto["descricao"],
            "quantidade": (
                f"{gasto['quantidade']:g}"
                if gasto["quantidade"] is not None else ""
            ),
            "unidade_medida": gasto["unidade_medida"] or "",
            "valor_unitario": (
                str(Decimal(gasto["valor_unitario_centavos"]) / 100)
                if gasto["valor_unitario_centavos"] is not None
                else ""
            ),
            "fornecedor": gasto["fornecedor"] or "",
            "valor": str(Decimal(gasto["valor_centavos"]) / 100)
        }

        if request.method == "POST":

            dados = {
                campo: request.form.get(campo, "").strip()
                for campo in dados
            }

            try:
                date.fromisoformat(dados["data_gasto"])

                if dados["categoria"] not in categorias:
                    raise ValueError("Selecione uma categoria.")

                if not dados["descricao"]:
                    raise ValueError("Informe a descrição da despesa.")

                quantidade = None
                valor_unitario = None

                if dados["quantidade"]:
                    quantidade = Decimal(
                        dados["quantidade"].replace(",", ".")
                    )

                    if not quantidade.is_finite() or quantidade <= 0:
                        raise ValueError("Informe uma quantidade válida.")

                if dados["valor_unitario"]:
                    valor_unitario = Decimal(
                        dados["valor_unitario"].replace(",", ".")
                    )

                    if not valor_unitario.is_finite() or valor_unitario <= 0:
                        raise ValueError("Informe um valor unitário válido.")

                    if valor_unitario * 100 != (
                        valor_unitario * 100
                    ).to_integral_value():
                        raise ValueError(
                            "Use até duas casas decimais no valor unitário."
                        )

                if quantidade is not None and valor_unitario is not None:
                    total = (quantidade * valor_unitario).quantize(
                        Decimal("0.01")
                    )

                elif dados["valor"]:
                    total = Decimal(dados["valor"].replace(",", "."))

                else:
                    raise ValueError(
                        "Informe o valor total ou a quantidade "
                        "e o valor unitário."
                    )

                if not total.is_finite() or total <= 0:
                    raise ValueError("Informe um valor total válido.")

                if total * 100 != (total * 100).to_integral_value():
                    raise ValueError(
                        "O valor total deve ter até duas casas decimais."
                    )

                valor_centavos = int(total * 100)

                valor_unitario_centavos = (
                    int(valor_unitario * 100)
                    if valor_unitario is not None else None
                )

                conexao.execute("""
                    UPDATE gastos
                    SET data_gasto = ?,
                        categoria = ?,
                        descricao = ?,
                        quantidade = ?,
                        unidade_medida = ?,
                        valor_unitario_centavos = ?,
                        valor_centavos = ?,
                        fornecedor = ?
                    WHERE id = ? AND usuario_id = ?
                """, (
                    dados["data_gasto"],
                    dados["categoria"],
                    dados["descricao"],
                    float(quantidade) if quantidade is not None else None,
                    dados["unidade_medida"] or None,
                    valor_unitario_centavos,
                    valor_centavos,
                    dados["fornecedor"] or None,
                    gasto_id,
                    usuario_id
                ))

                conexao.commit()

                return redirect(url_for("pagina_gastos"))

            except (ValueError, InvalidOperation) as e:
                erro = str(e)

        return render_template_string("""
<!DOCTYPE html>
<html lang="pt-br">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <title>Editar despesa — AviData</title>

    <style>
        body {
            font-family: Arial, sans-serif;
            background: #F6F3EB;
            color: #303630;
            margin: 0;
            padding: 40px;
        }

        h1 {
            color: #24543D;
        }

        .formulario {
            background: white;
            padding: 30px;
            border-radius: 10px;
        }

        .campos {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 20px;
        }

        .campo {
            display: flex;
            flex-direction: column;
            gap: 8px;
        }

        label {
            font-weight: bold;
        }

        input, select {
            padding: 12px;
            border: 1px solid #B8CEB8;
            border-radius: 6px;
            font-size: 16px;
            min-width: 0;
        }

        button {
            background: #3F7854;
            color: white;
            border: none;
            padding: 12px 24px;
            border-radius: 8px;
            cursor: pointer;
            margin-top: 25px;
        }

        .erro {
            color: #A52A2A;
        }

        .rodape {
            margin-top: 50px;
            padding: 20px 0;
            border-top: 1px solid #DDE4D9;
            display: flex;
            justify-content: space-between;
            color: #778177;
            font-size: 13px;
        }

        @media (max-width: 700px) {
            body {
                padding: 20px;
            }

            .campos {
                grid-template-columns: 1fr;
            }

            .rodape {
                flex-wrap: wrap;
                gap: 12px;
            }
        }
    </style>
</head>

<body>

    <main>

        <h1>Editar despesa</h1>

        <div class="formulario">

            <p>Corrija as informações e clique em Salvar alterações.</p>

            {% if erro %}
                <p class="erro">{{ erro }}</p>
            {% endif %}

            <form method="POST">

                <div class="campos">

                    <div class="campo">
                        <label>Data da compra</label>
                        <input
                            type="date"
                            name="data_gasto"
                            value="{{ dados.data_gasto }}"
                            required
                        >
                    </div>

                    <div class="campo">
                        <label>Categoria</label>
                        <select name="categoria" required>
                            {% for categoria in categorias %}
                                <option value="{{ categoria }}"
                                    {% if dados.categoria == categoria %}selected{% endif %}>
                                    {{ categoria }}
                                </option>
                            {% endfor %}
                        </select>
                    </div>

                    <div class="campo">
                        <label>Descrição</label>
                        <input
                            type="text"
                            name="descricao"
                            value="{{ dados.descricao }}"
                            required
                        >
                    </div>

                    <div class="campo">
                        <label>Quantidade (opcional)</label>
                        <input
                            type="number"
                            id="quantidade"
                            name="quantidade"
                            value="{{ dados.quantidade }}"
                            min="0.01"
                            step="0.01"
                        >
                    </div>

                    <div class="campo">
                        <label>Unidade de medida (opcional)</label>
                        <select name="unidade_medida">
                            <option value="">Selecione</option>
                            {% for unidade in unidades %}
                                <option value="{{ unidade }}"
                                    {% if dados.unidade_medida == unidade %}selected{% endif %}>
                                    {{ unidade }}
                                </option>
                            {% endfor %}
                        </select>
                    </div>

                    <div class="campo">
                        <label>Valor unitário (R$) — opcional</label>
                        <input
                            type="number"
                            id="valor_unitario"
                            name="valor_unitario"
                            value="{{ dados.valor_unitario }}"
                            min="0.01"
                            step="0.01"
                        >
                    </div>

                    <div class="campo">
                        <label>Fornecedor (opcional)</label>
                        <input
                            type="text"
                            name="fornecedor"
                            value="{{ dados.fornecedor }}"
                        >
                    </div>

                    <div class="campo">
                        <label>Valor total (R$)</label>
                        <input
                            type="number"
                            id="valor"
                            name="valor"
                            value="{{ dados.valor }}"
                            min="0.01"
                            step="0.01"
                        >
                    </div>

                </div>

                <p>
                    Se informar quantidade e valor unitário,
                    o total será calculado automaticamente.
                </p>

                <button type="submit">
                    Salvar alterações
                </button>

            </form>

            <p>
                <a href="{{ url_for('pagina_gastos') }}">
                    Voltar para Gastos
                </a>
            </p>

        </div>

    </main>

    <footer class="rodape">
        <span>© 2026 AviData · Protótipo acadêmico</span>
        <span>Versão MVP</span>
    </footer>

    <script>
        const quantidade = document.getElementById("quantidade");
        const unitario = document.getElementById("valor_unitario");
        const total = document.getElementById("valor");

        function calcularTotal() {
            const qtd = Number(quantidade.value);
            const preco = Number(unitario.value);

            if (quantidade.value && unitario.value &&
                qtd > 0 && preco > 0) {
                total.value = (qtd * preco).toFixed(2);
            }
        }

        quantidade.addEventListener("input", calcularTotal);
        unitario.addEventListener("input", calcularTotal);
    </script>

</body>
</html>
        """,
            dados=dados,
            categorias=categorias,
            unidades=[
                "Unidade", "kg", "g", "L", "mL",
                "Saco", "Caixa", "Pacote", "Serviço"
            ],
            erro=erro
        )

    finally:
        conexao.close()

def verificar_separacao_usuarios():
    """Evita executar a aplicação nova sobre o banco antigo sem migração."""
    with conectar_banco() as conexao:
        for tabela in ("lotes", "registros_ovos", "movimentacoes", "gastos"):
            colunas = {
                coluna["name"]
                for coluna in conexao.execute(f"PRAGMA table_info({tabela})")
            }
            if "usuario_id" not in colunas:
                raise RuntimeError(
                    "Execute primeiro: python preparar_usuarios_avidata.py "
                    f"(falta usuario_id em {tabela})."
                )


if __name__ == "__main__":

    criar_tabela_usuarios()
    criar_tabela_movimentacoes()
    criar_tabela_gastos()
    atualizar_campos_gastos()
    verificar_separacao_usuarios()
   
    app.run(debug=True)