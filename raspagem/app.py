import sys

from fastapi import FastAPI
from fastapi.responses import JSONResponse
import subprocess
import threading

# NOVO: pra ler o arquivo de status que o raspagem.py grava no final
import estado
import config

app = FastAPI()

raspagem_em_andamento = threading.Lock()

# NOVO: mesmos caminhos usados dentro do raspagem.py
CAMINHO_STATUS_EXECUCAO = config.CAMINHO_STATUS_EXECUCAO
CAMINHO_ESTADO_RASPAGEM = config.CAMINHO_ESTADO_RASPAGEM


@app.get("/")
def status():
    return {"status": "no ar", "raspagem_em_andamento": raspagem_em_andamento.locked()}


@app.post("/raspagem")
def rodar_raspagem():
    """
    Roda o script raspagem.py e devolve, além do log, se a semana baixada
    é diferente da última conhecida ("novo": true/false) e o timestamp de
    quando terminou (usado depois pra confirmar que o Qlik atualizou o
    parquet DEPOIS dessa execução, e não antes).
    """
    if not raspagem_em_andamento.acquire(blocking=False):
        return JSONResponse(status_code=409, content={
            "erro": "já existe uma raspagem em andamento, aguarde ela terminar antes de tentar de novo",
        })

    try:
        resultado = subprocess.run(
            [sys.executable, "raspagem.py"],
            capture_output=True,
            text=True,
            cwd=config.BASE_DIR,
        )
    finally:
        raspagem_em_andamento.release()

    if resultado.returncode != 0:
        return JSONResponse(status_code=500, content={
            "erro": "a raspagem falhou",
            "detalhes": resultado.stderr[-4000:],
        })

    # NOVO: lê o status que o próprio raspagem.py acabou de gravar
    status_execucao = estado.ler_estado(CAMINHO_STATUS_EXECUCAO)

    return {
        "status": "ok",
        "log": resultado.stdout[-4000:],
        "novo": status_execucao.get("novo", False),
        "semana": status_execucao.get("semana"),
        "timestamp_conclusao": status_execucao.get("timestamp_conclusao"),
    }


@app.post("/confirmar-semana")
def confirmar_semana(semana: str):
    """
    Marca uma semana como "totalmente processada" (raspagem + Qlik +
    análise, tudo certo). O n8n só deve chamar isso DEPOIS que /analise
    responder com sucesso - é só nesse momento que a comparação de
    "novo" (lá no raspagem.py) passa a considerar essa semana como já vista.

    Se essa chamada nunca acontecer (ex: o Qlik nunca atualizou a tempo),
    a próxima tentativa vai continuar enxergando "novo": true pra essa
    mesma semana - exatamente o comportamento que você quer pros retries.
    """
    estado.salvar_estado(CAMINHO_ESTADO_RASPAGEM, {"semana_confirmada": semana})
    return {"status": "ok", "semana_confirmada": semana}
