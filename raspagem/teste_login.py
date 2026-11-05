"""
Teste isolado do LOGIN na Nielsen, com o navegador VISÍVEL (não headless).

Uso (na pasta raspagem, com o .venv ativado):
    python teste_login.py

- Lê NIELSEN_USUARIO / NIELSEN_SENHA do ambiente ou do .env na raiz do repo.
- Não baixa relatório nenhum, não mexe em estado/status.
- Imprime cada etapa, salva screenshot de cada passo em debug/login_teste/
  e deixa o navegador aberto no final até você apertar Enter.
"""
import os
import sys
import time
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

URL = "https://calatam.connect.nielseniq.com/discover/report/flow/CALATAM-2859448/CALATAM-2859448"
PASTA_SHOTS = Path(__file__).parent / "debug" / "login_teste"


def carregar_env():
    for pasta in [Path(__file__).parent, Path(__file__).parent.parent]:
        env = pasta / ".env"
        if env.exists():
            for linha in env.read_text(encoding="utf-8").splitlines():
                linha = linha.strip()
                if linha and not linha.startswith("#") and "=" in linha:
                    k, v = linha.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            return


carregar_env()
USUARIO = os.environ.get("NIELSEN_USUARIO")
SENHA = os.environ.get("NIELSEN_SENHA")

HEADLESS = "--headless" in sys.argv
_passo = 0


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def shot(nav, nome):
    global _passo
    _passo += 1
    PASTA_SHOTS.mkdir(parents=True, exist_ok=True)
    caminho = PASTA_SHOTS / f"{_passo:02d}_{nome}.png"
    try:
        nav.save_screenshot(str(caminho))
        log(f"  screenshot: {caminho.name} | url: {nav.current_url}")
    except Exception as e:
        log(f"  (screenshot falhou: {e})")


def achar_campo(nav, seletores, timeout=30):
    """Tenta vários seletores (os IDs 'inputNN' do Okta são gerados dinamicamente)."""
    fim = time.time() + timeout
    while time.time() < fim:
        for by, sel in seletores:
            for el in nav.find_elements(by, sel):
                if el.is_displayed():
                    log(f"  campo encontrado via {by}={sel}")
                    return el
        time.sleep(0.5)
    return None


def main():
    if not USUARIO or not SENHA:
        raise SystemExit("Defina NIELSEN_USUARIO e NIELSEN_SENHA (ambiente ou .env).")

    options = Options()  # visível por padrão; use --headless para o modo de produção
    if HEADLESS:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36")
    else:
        options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_experimental_option("detach", True)  # não fecha sozinho

    # CHROMEDRIVER_PATH (opcional): caminho de um chromedriver.exe já baixado manualmente.
    caminho_driver = os.environ.get("CHROMEDRIVER_PATH")
    if caminho_driver:
        log(f"Usando chromedriver local: {caminho_driver}")
        nav = webdriver.Chrome(service=Service(caminho_driver), options=options)
    else:
        try:
            log("Iniciando Chrome via Selenium Manager...")
            nav = webdriver.Chrome(options=options)
        except Exception as e:
            log(f"Selenium Manager falhou ({type(e).__name__}); tentando webdriver_manager...")
            nav = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    try:
        nav.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        })

        log("Abrindo página de login...")
        nav.get(URL)
        shot(nav, "pagina_inicial")

        log("Procurando campo de usuário (ID input27 original + alternativas)...")
        campo_user = achar_campo(nav, [
            (By.ID, "input27"),
            (By.NAME, "identifier"),
            (By.CSS_SELECTOR, "input[autocomplete='username']"),
            (By.CSS_SELECTOR, "input[type='text']"),
            (By.CSS_SELECTOR, "input[type='email']"),
        ])
        if not campo_user:
            shot(nav, "SEM_campo_usuario")
            log("FALHA: campo de usuário não apareceu.")
            return
        log(f"  id real do campo usuário: {campo_user.get_attribute('id')!r}")
        campo_user.send_keys(USUARIO)
        shot(nav, "usuario_digitado")
        campo_user.send_keys(Keys.RETURN)

        log("Procurando campo de senha (ID input52 original + alternativas)...")
        campo_senha = achar_campo(nav, [
            (By.ID, "input52"),
            (By.NAME, "credentials.passcode"),
            (By.CSS_SELECTOR, "input[type='password']"),
        ])
        if not campo_senha:
            shot(nav, "SEM_campo_senha")
            log("FALHA: campo de senha não apareceu (veja o screenshot/tela: pode ser MFA, "
                "erro de usuário ou outra etapa).")
            return
        log(f"  id real do campo senha: {campo_senha.get_attribute('id')!r}")
        campo_senha.send_keys(SENHA)
        shot(nav, "senha_digitada")
        campo_senha.send_keys(Keys.RETURN)

        log("Aguardando o relatório carregar (até 90s). Se aparecer MFA/erro, acompanhe na tela...")
        try:
            WebDriverWait(nav, 90).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "[col-id='col3']"))
            )
            shot(nav, "LOGIN_OK")
            log("SUCESSO: login concluído e relatório carregado.")
        except Exception:
            shot(nav, "LOGIN_NAO_COMPLETOU")
            log("FALHA: login não completou em 90s. Texto visível na tela:")
            try:
                print(nav.find_element(By.TAG_NAME, "body").text[:1500])
            except Exception:
                pass
    finally:
        if not HEADLESS:
            input("\nNavegador aberto para inspeção. Aperte Enter para fechar... ")
        nav.quit()


if __name__ == "__main__":
    main()
