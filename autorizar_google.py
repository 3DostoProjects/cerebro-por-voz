"""
Cérebro por Voz: autorização do Google Calendar
Dostoiewsky Carvalho | DostoLab Tecnologia LTDA | https://dostolab.com.br
Licença: veja o arquivo LICENSE

Autoriza o acesso ao Google Calendar via OAuth2.
Roda uma vez (ou quando o token expirar) — abre o browser para login.
Gera o arquivo google_token.json na pasta do projeto.

Uso:
    python3 autorizar_google.py
"""

import os
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from dotenv import load_dotenv

load_dotenv()

SCOPES = ["https://www.googleapis.com/auth/calendar"]
TOKEN_FILE = os.getenv("GOOGLE_TOKEN_FILE", "google_token.json")
CREDENTIALS_FILE = "credentials.json"


def autorizar():
    creds = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            print("Token expirado. Renovando...")
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                print(f"❌ Arquivo '{CREDENTIALS_FILE}' não encontrado.")
                print("Baixe em: https://console.cloud.google.com → APIs & Services → Credentials")
                return

            print("Abrindo navegador para autorização...")
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    print(f"✅ Autorização concluída. Token salvo em: {TOKEN_FILE}")


if __name__ == "__main__":
    autorizar()
