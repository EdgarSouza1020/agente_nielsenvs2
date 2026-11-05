from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager
import time
import os
import re
import glob
import shutil

# NOVO: módulo de "memória em disco" (arquivo estado.py, mesma pasta deste script)
import estado
import config

USUARIO = os.environ.get("NIELSEN_USUARIO")
SENHA = os.environ.get("NIELSEN_SENHA")

pasta_download_temp = str(config.PASTA_DOWNLOAD_TEMP)

pasta_debug = str(config.PASTA_DEBUG)

PASTA_SAIDA_BASE = config.PASTA_SAIDA_BASE

# NOVO: onde fica guardada a "última semana já vista" (memória entre execuções)
# e o "status da última execução" (o que a API /raspagem lê pra responder ao n8n).
# Ficam na mesma pasta de rede dos arquivos baixados, então dá pra inspecionar
# facilmente (é só abrir o .json em qualquer editor de texto).
CAMINHO_ESTADO_RASPAGEM = config.CAMINHO_ESTADO_RASPAGEM
CAMINHO_STATUS_EXECUCAO = config.CAMINHO_STATUS_EXECUCAO

relatorios = [
    ("https://calatam.connect.nielseniq.com/discover/report/flow/CALATAM-2859448/CALATAM-2859448", "Varejo", os.path.join(PASTA_SAIDA_BASE, "Produto")),
    ("https://calatam.connect.nielseniq.com/discover/report/flow/CALATAM-2859515/CALATAM-2859515", "Atacado", os.path.join(PASTA_SAIDA_BASE, "Produto")),
    ("https://calatam.connect.nielseniq.com/discover/report/flow/CALATAM-2859476/CALATAM-2859476", "Varejo", os.path.join(PASTA_SAIDA_BASE, "Marca")),
    ("https://calatam.connect.nielseniq.com/discover/report/flow/CALATAM-2859503/CALATAM-2859503", "Atacado", os.path.join(PASTA_SAIDA_BASE, "Marca")),
    ("https://calatam.connect.nielseniq.com/discover/report/flow/CALATAM-2859409/CALATAM-2859409", "Varejo", os.path.join(PASTA_SAIDA_BASE, "Categoria")),
    ("https://calatam.connect.nielseniq.com/discover/report/flow/CALATAM-2806083/CALATAM-2806083", "Atacado", os.path.join(PASTA_SAIDA_BASE, "Categoria")),
]


def extrair_semana(texto_periodo):
    """
    Pega o identificador de semana (ex: 'S30') dentro do texto capturado na
    tela. Usei findall + pega o ÚLTIMO encontrado porque o texto às vezes vem
    como um intervalo (ex: 'Sem até S30 26-07-26'), e o que importa pra saber
    se tem dado novo é o fim do intervalo, não o começo.
    """
    encontrados = re.findall(r"[Ss]\d{1,2}", texto_periodo)
    if encontrados:
        return encontrados[-1].upper()
    # Se não achar nenhum padrão tipo 'S30', usa o texto inteiro como
    # identificador mesmo (melhor que perder a comparação silenciosamente).
    return texto_periodo.strip()


def _achar_campo_visivel(navegador, seletores, timeout=30):
    fim = time.time() + timeout
    while time.time() < fim:
        for by, sel in seletores:
            for el in navegador.find_elements(by, sel):
                if el.is_displayed():
                    return el
        time.sleep(0.5)
    salvar_evidencias_debug(navegador, "login_campo_nao_encontrado")
    raise RuntimeError(
        f"Campo de login não encontrado (seletores testados: {seletores}). "
        "Veja debug/erro_login_campo_nao_encontrado.png (pode ser MFA ou mudança na página)."
    )


def fazer_login(navegador, url_primeiro_relatorio):
    navegador.get(url_primeiro_relatorio)

    # A Nielsen trocou a página de login (campos agora são id="username" /
    # id="password"). Mantemos os IDs antigos como fallback.
    campo_usuario = _achar_campo_visivel(navegador, [
        (By.ID, "username"),
        (By.ID, "input27"),
        (By.NAME, "identifier"),
        (By.CSS_SELECTOR, "input[type='text']"),
        (By.CSS_SELECTOR, "input[type='email']"),
    ])
    campo_usuario.send_keys(USUARIO)
    campo_usuario.send_keys(Keys.RETURN)

    campo_senha = _achar_campo_visivel(navegador, [
        (By.ID, "password"),
        (By.ID, "input52"),
        (By.NAME, "credentials.passcode"),
        (By.CSS_SELECTOR, "input[type='password']"),
    ])
    campo_senha.send_keys(SENHA)
    campo_senha.send_keys(Keys.RETURN)

    try:
        WebDriverWait(navegador, 90).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "[col-id='col3']"))
        )
    except Exception:
        salvar_evidencias_debug(navegador, "login_nao_completou")
        raise RuntimeError(
            "O login não completou dentro do tempo esperado. "
            "Veja debug/erro_login_nao_completou.png para entender o motivo."
        )


def baixar_relatorio_nielsen(navegador, url_relatorio, sufixo, pasta_destino):
    navegador.get(url_relatorio)

    wait = WebDriverWait(navegador, 15)
    wait_relatorio = WebDriverWait(navegador, 150)

    celula_period = wait_relatorio.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "[col-id='col3'] .ag-group-value")))
    nome_arquivo = celula_period.text.strip()
    print(f"Período capturado: {nome_arquivo}")

    navegador.execute_script("arguments[0].scrollIntoView({block: 'center'});", celula_period)
    time.sleep(1)

    actions = ActionChains(navegador)
    actions.context_click(celula_period).perform()

    time.sleep(1)

    opcao_export = wait.until(EC.element_to_be_clickable((By.XPATH, "//*[contains(text(), 'Export')]")))
    actions.move_to_element(opcao_export).perform()

    time.sleep(1)

    opcao_excel = wait.until(EC.element_to_be_clickable((By.XPATH, "//*[contains(text(), 'Excel Export')]")))
    opcao_excel.click()

    time.sleep(10)
    arquivos = glob.glob(os.path.join(pasta_download_temp, "*.xlsx"))
    arquivo_mais_recente = max(arquivos, key=os.path.getctime)

    nome_limpo = nome_arquivo.replace("/", "-").replace("\\", "-").replace(":", "-")
    os.makedirs(pasta_destino, exist_ok=True)
    caminho_destino = os.path.join(pasta_destino, f"{nome_limpo} - {sufixo}.xlsx")
    shutil.move(arquivo_mais_recente, caminho_destino)

    print(f"Arquivo salvo como: {caminho_destino}")

    # NOVO: devolve o texto do período pra quem chamou poder registrar a semana
    return nome_arquivo


def salvar_evidencias_debug(navegador, tag):
    os.makedirs(pasta_debug, exist_ok=True)
    try:
        navegador.save_screenshot(os.path.join(pasta_debug, f"erro_{tag}.png"))
        with open(os.path.join(pasta_debug, f"erro_{tag}.html"), "w", encoding="utf-8") as f:
            f.write(navegador.page_source)
        print(f"[debug] URL no momento do erro: {navegador.current_url}")
        print(f"[debug] Evidências salvas em: {pasta_debug}")
    except Exception as debug_err:
        print(f"[debug] Não foi possível capturar evidências: {debug_err}")


def registrar_resultado_semana(semana_atual):
    """
    Compara a semana baixada agora com a última semana CONFIRMADA (ver
    /confirmar-semana no app.py) e grava o status da execução
    (CAMINHO_STATUS_EXECUCAO), que é o que a API /raspagem lê pra
    responder ao n8n com "novo": true/false.

    IMPORTANTE: aqui a gente só LÊ o estado, nunca escreve nele. Se
    escrevêssemos aqui (assim que detecta a semana nova), e o Qlik
    demorasse a atualizar o parquet, a PRÓXIMA tentativa (ex: no dia
    seguinte) acharia que essa semana "já foi vista" e desistiria sem
    nunca ter processado ela de verdade. Por isso o estado só é
    atualizado depois que a análise roda com sucesso (endpoint
    /confirmar-semana, chamado pelo n8n).
    """
    status = {
        "semana": semana_atual,
        "novo": False,
        "timestamp_conclusao": time.time(),
    }

    if semana_atual is not None:
        estado_confirmado = estado.ler_estado(CAMINHO_ESTADO_RASPAGEM)
        semana_confirmada = estado_confirmado.get("semana_confirmada")
        status["novo"] = semana_atual != semana_confirmada
    else:
        print("[aviso] Não foi possível capturar o período de nenhum relatório - "
              "não dá pra saber se há novidade.")

    estado.salvar_estado(CAMINHO_STATUS_EXECUCAO, status)
    print(f"[estado] semana={status['semana']} novo={status['novo']}")


def main():
    os.makedirs(pasta_download_temp, exist_ok=True)

    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_experimental_option("prefs", {
        "download.default_directory": pasta_download_temp,
        "download.prompt_for_download": False,
        "safebrowsing.enabled": True,
    })

    try:
        # Selenium Manager (embutido no selenium) acha/baixa o driver certo
        navegador = webdriver.Chrome(options=options)
    except Exception as e:
        print(f"[aviso] Selenium Manager falhou ({type(e).__name__}); usando webdriver_manager.")
        servico = Service(ChromeDriverManager().install())
        navegador = webdriver.Chrome(service=servico, options=options)

    # NOVO: guarda a semana do primeiro relatório baixado com sucesso
    semana_atual = None

    try:
        navegador.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        })

        navegador.execute_cdp_cmd("Page.setDownloadBehavior", {
            "behavior": "allow",
            "downloadPath": pasta_download_temp,
        })

        fazer_login(navegador, relatorios[0][0])

        for i, (url_relatorio, sufixo, pasta_destino) in enumerate(relatorios):
            categoria = os.path.basename(pasta_destino)
            try:
                nome_arquivo = baixar_relatorio_nielsen(navegador, url_relatorio, sufixo, pasta_destino)
                # NOVO: só precisa capturar a semana uma vez (todos os
                # relatórios são do mesmo período), então usa o primeiro.
                if i == 0:
                    semana_atual = extrair_semana(nome_arquivo)
            except Exception as e:
                print(f"Erro ao baixar relatório de {categoria} - {sufixo}: {e}")
                salvar_evidencias_debug(navegador, f"{categoria}_{sufixo}")
    finally:
        navegador.quit()

    # NOVO: registra o resultado pra API poder responder ao n8n se teve novidade
    registrar_resultado_semana(semana_atual)


if __name__ == "__main__":
    main()
