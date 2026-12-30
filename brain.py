"""
Cérebro por Voz: servidor MCP com as ferramentas acionadas por voz
Dostoiewsky Carvalho | DostoLab Tecnologia LTDA | https://dostolab.com.br
Licença: veja o arquivo LICENSE

Integrações:
  - GitHub (issues)
  - Notion (notas e tarefas)
  - Google Calendar (eventos e agenda)
"""

from mcp.server.fastmcp import FastMCP
from dotenv import load_dotenv
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests
import os
import logging

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("cerebro-por-voz")

mcp = FastMCP("Cérebro por Voz")

# ── Credenciais ──────────────────────────────────────────────────────────────

GITHUB_TOKEN     = os.getenv("GITHUB_TOKEN")
GITHUB_OWNER     = os.getenv("GITHUB_OWNER")
GITHUB_REPO      = os.getenv("GITHUB_REPO", "")
NOTION_TOKEN     = os.getenv("NOTION_TOKEN")
NOTION_DB_ID     = os.getenv("NOTION_DATABASE_ID")
GOOGLE_TOKEN_FILE = os.getenv("GOOGLE_TOKEN_FILE", "google_token.json")
GCAL_TIMEZONE    = os.getenv("GCAL_TIMEZONE", "America/Sao_Paulo")

# ─────────────────────────────────────────────────────────────────────────────
# GITHUB
# ─────────────────────────────────────────────────────────────────────────────

@mcp.tool()
def criar_issue_github(titulo: str, descricao: str, repositorio: str = GITHUB_REPO) -> dict:
    """
    Cria uma issue no GitHub. Use quando o usuário quiser registrar um bug,
    tarefa ou melhoria. Exemplos: 'cria uma issue sobre o bug do login',
    'registra uma issue de melhoria no painel'. Responda sempre em português.

    titulo: título claro e objetivo da issue
    descricao: descrição detalhada do problema, tarefa ou ideia
    repositorio: nome do repositório no GitHub (padrão: o do arquivo .env)
    """
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
    }
    url = f"https://api.github.com/repos/{GITHUB_OWNER}/{repositorio}/issues"
    response = requests.post(url, json={"title": titulo, "body": descricao}, headers=headers)

    if response.status_code == 201:
        data = response.json()
        logger.info(f"Issue #{data['number']} criada: {titulo}")
        return {
            "sucesso": True,
            "mensagem": f"Issue #{data['number']} criada com sucesso no repositório {repositorio}.",
            "numero": data["number"],
            "url": data["html_url"],
        }
    logger.error(f"Erro ao criar issue: {response.status_code}")
    return {"sucesso": False, "mensagem": f"Erro ao criar issue: {response.status_code}"}


@mcp.tool()
def listar_issues_github(repositorio: str = GITHUB_REPO, limite: int = 5) -> dict:
    """
    Lista as issues abertas mais recentes de um repositório no GitHub.
    Use quando o usuário perguntar 'quais são as issues abertas?' ou
    'o que está pendente no GitHub?'. Responda sempre em português.

    repositorio: nome do repositório no GitHub (padrão: o do arquivo .env)
    limite: quantidade de issues a retornar (padrão: 5, máximo: 10)
    """
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
    }
    url = f"https://api.github.com/repos/{GITHUB_OWNER}/{repositorio}/issues"
    params = {"state": "open", "per_page": min(limite, 10), "sort": "created", "direction": "desc"}
    response = requests.get(url, headers=headers, params=params)

    if response.status_code == 200:
        issues = response.json()
        lista = [{"numero": i["number"], "titulo": i["title"]} for i in issues]
        return {
            "sucesso": True,
            "mensagem": f"{len(lista)} issue(s) aberta(s) no repositório {repositorio}.",
            "issues": lista,
        }
    return {"sucesso": False, "mensagem": f"Erro ao listar issues: {response.status_code}"}


@mcp.tool()
def fechar_issue_github(numero_issue: int, repositorio: str = GITHUB_REPO) -> dict:
    """
    Fecha uma issue existente no GitHub. Use quando o usuário disser
    'fecha a issue número X' ou 'resolve a issue X'. Responda sempre em português.

    numero_issue: número da issue a ser fechada
    repositorio: nome do repositório no GitHub (padrão: o do arquivo .env)
    """
    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
    }
    url = f"https://api.github.com/repos/{GITHUB_OWNER}/{repositorio}/issues/{numero_issue}"
    response = requests.patch(url, json={"state": "closed"}, headers=headers)

    if response.status_code == 200:
        return {
            "sucesso": True,
            "mensagem": f"Issue #{numero_issue} fechada com sucesso.",
        }
    return {"sucesso": False, "mensagem": f"Erro ao fechar issue: {response.status_code}"}


# ─────────────────────────────────────────────────────────────────────────────
# NOTION
# ─────────────────────────────────────────────────────────────────────────────

def _notion_headers():
    return {
        "Authorization": f"Bearer {NOTION_TOKEN}",
        "Content-Type": "application/json",
        "Notion-Version": "2022-06-28",
    }


_notion_title_prop_cache: dict[str, str] = {}

def _get_notion_title_prop(database_id: str) -> str:
    """
    Descobre dinamicamente o nome da propriedade 'title' do database.
    Cacheia o resultado para evitar chamadas repetidas.
    """
    if database_id in _notion_title_prop_cache:
        return _notion_title_prop_cache[database_id]

    url = f"https://api.notion.com/v1/databases/{database_id}"
    response = requests.get(url, headers=_notion_headers())

    if response.status_code == 200:
        props = response.json().get("properties", {})
        for nome_prop, dados_prop in props.items():
            if dados_prop.get("type") == "title":
                _notion_title_prop_cache[database_id] = nome_prop
                logger.info(f"Propriedade título do Notion encontrada: '{nome_prop}'")
                return nome_prop

    logger.warning("Não foi possível descobrir a propriedade título. Usando 'Name' como fallback.")
    return "Name"


@mcp.tool()
def criar_nota_notion(titulo: str, conteudo: str) -> dict:
    """
    Cria uma nova página no database de tarefas do Notion.
    Use quando o usuário quiser anotar uma ideia, tarefa ou observação.
    Exemplos: 'anota no Notion: ideia de produto X', 'registra no Notion que
    preciso revisar o painel'. Responda sempre em português.

    titulo: título da nota ou tarefa
    conteudo: texto completo a ser salvo na página
    """
    url = "https://api.notion.com/v1/pages"
    titulo_prop = _get_notion_title_prop(NOTION_DB_ID)
    payload = {
        "parent": {"database_id": NOTION_DB_ID},
        "properties": {
            titulo_prop: {
                "title": [{"text": {"content": titulo}}]
            }
        },
        "children": [
            {
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{"type": "text", "text": {"content": conteudo}}]
                },
            }
        ],
    }
    response = requests.post(url, json=payload, headers=_notion_headers())

    if response.status_code == 200:
        data = response.json()
        logger.info(f"Nota criada no Notion: {titulo}")
        return {
            "sucesso": True,
            "mensagem": f"Nota '{titulo}' criada com sucesso no Notion.",
            "url": data.get("url", ""),
        }
    logger.error(f"Erro Notion: {response.status_code} — {response.text}")
    return {"sucesso": False, "mensagem": f"Erro ao criar nota no Notion: {response.status_code}"}


@mcp.tool()
def buscar_no_notion(query: str, limite: int = 5) -> dict:
    """
    Busca páginas no workspace do Notion por palavras-chave.
    Use quando o usuário perguntar 'procura no Notion sobre X' ou
    'tem alguma nota sobre reunião com cliente?'. Responda sempre em português.

    query: palavras-chave para buscar
    limite: número máximo de resultados (padrão: 5)
    """
    url = "https://api.notion.com/v1/search"
    payload = {"query": query, "page_size": min(limite, 10)}
    response = requests.post(url, json=payload, headers=_notion_headers())

    if response.status_code == 200:
        resultados = response.json().get("results", [])
        paginas = []
        for r in resultados:
            props = r.get("properties", {})
            nome = ""
            for prop in props.values():
                if prop.get("type") == "title":
                    textos = prop.get("title", [])
                    nome = "".join(t.get("plain_text", "") for t in textos)
                    break
            paginas.append({"titulo": nome or "(sem título)", "url": r.get("url", "")})

        return {
            "sucesso": True,
            "mensagem": f"{len(paginas)} resultado(s) encontrado(s) no Notion para '{query}'.",
            "resultados": paginas,
        }
    return {"sucesso": False, "mensagem": f"Erro ao buscar no Notion: {response.status_code}"}


@mcp.tool()
def listar_tarefas_notion(limite: int = 5) -> dict:
    """
    Lista as páginas mais recentes do database de tarefas no Notion.
    Use quando o usuário perguntar 'quais são minhas tarefas?' ou
    'o que tenho anotado no Notion?'. Responda sempre em português.

    limite: número máximo de tarefas a retornar (padrão: 5)
    """
    url = f"https://api.notion.com/v1/databases/{NOTION_DB_ID}/query"
    payload = {"page_size": min(limite, 10)}
    response = requests.post(url, json=payload, headers=_notion_headers())

    if response.status_code == 200:
        resultados = response.json().get("results", [])
        tarefas = []
        for r in resultados:
            props = r.get("properties", {})
            nome = ""
            for prop in props.values():
                if prop.get("type") == "title":
                    textos = prop.get("title", [])
                    nome = "".join(t.get("plain_text", "") for t in textos)
                    break
            tarefas.append({"titulo": nome or "(sem título)", "url": r.get("url", "")})

        return {
            "sucesso": True,
            "mensagem": f"{len(tarefas)} tarefa(s) encontrada(s) no Notion.",
            "tarefas": tarefas,
        }
    return {"sucesso": False, "mensagem": f"Erro ao listar tarefas: {response.status_code}"}


# ─────────────────────────────────────────────────────────────────────────────
# GOOGLE CALENDAR
# ─────────────────────────────────────────────────────────────────────────────

def _get_gcal_service():
    """Retorna o serviço autenticado do Google Calendar."""
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    SCOPES = ["https://www.googleapis.com/auth/calendar"]
    creds = None

    if os.path.exists(GOOGLE_TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(GOOGLE_TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(GOOGLE_TOKEN_FILE, "w") as token:
                token.write(creds.to_json())
        else:
            raise RuntimeError(
                "Token do Google Calendar não encontrado ou expirado. "
                "Execute: python3 autorizar_google.py"
            )

    return build("calendar", "v3", credentials=creds)


@mcp.tool()
def listar_eventos_hoje() -> dict:
    """
    Lista os eventos do Google Calendar para hoje.
    Use quando o usuário perguntar 'o que tenho hoje?', 'qual minha agenda?'
    ou 'tenho alguma reunião hoje?'. Responda sempre em português.
    """
    try:
        service = _get_gcal_service()
        tz = ZoneInfo(GCAL_TIMEZONE)
        agora = datetime.now(tz)
        inicio_dia = agora.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        fim_dia    = agora.replace(hour=23, minute=59, second=59, microsecond=0).isoformat()

        result = service.events().list(
            calendarId="primary",
            timeMin=inicio_dia,
            timeMax=fim_dia,
            singleEvents=True,
            orderBy="startTime",
        ).execute()

        eventos = result.get("items", [])
        lista = []
        for e in eventos:
            inicio = e["start"].get("dateTime", e["start"].get("date", ""))
            if "T" in inicio:
                hora = datetime.fromisoformat(inicio).strftime("%H:%M")
            else:
                hora = "dia todo"
            lista.append({"titulo": e.get("summary", "(sem título)"), "hora": hora})

        if not lista:
            return {"sucesso": True, "mensagem": "Você não tem eventos agendados para hoje."}

        return {
            "sucesso": True,
            "mensagem": f"Você tem {len(lista)} evento(s) hoje.",
            "eventos": lista,
        }
    except Exception as e:
        logger.error(f"Erro Google Calendar: {e}")
        return {"sucesso": False, "mensagem": str(e)}


@mcp.tool()
def criar_evento_calendario(
    titulo: str,
    data_hora: str,
    duracao_minutos: int = 60,
    descricao: str = ""
) -> dict:
    """
    Cria um evento no Google Calendar. Use quando o usuário disser
    'agenda reunião amanhã às 15h', 'cria um evento X na sexta às 10h'
    ou similar. Responda sempre em português.

    titulo: nome do evento
    data_hora: data e hora no formato ISO 8601, ex: '2025-05-08T15:00:00'
               Interprete expressões como 'amanhã às 15h' para o formato correto.
    duracao_minutos: duração em minutos (padrão: 60)
    descricao: descrição opcional do evento
    """
    try:
        service = _get_gcal_service()
        inicio = datetime.fromisoformat(data_hora)
        fim    = inicio + timedelta(minutes=duracao_minutos)

        evento = {
            "summary": titulo,
            "description": descricao,
            "start": {"dateTime": inicio.isoformat(), "timeZone": GCAL_TIMEZONE},
            "end":   {"dateTime": fim.isoformat(),    "timeZone": GCAL_TIMEZONE},
        }

        result = service.events().insert(calendarId="primary", body=evento).execute()
        logger.info(f"Evento criado: {titulo} em {data_hora}")
        return {
            "sucesso": True,
            "mensagem": f"Evento '{titulo}' criado para {inicio.strftime('%d/%m às %H:%M')}.",
            "url": result.get("htmlLink", ""),
        }
    except Exception as e:
        logger.error(f"Erro ao criar evento: {e}")
        return {"sucesso": False, "mensagem": str(e)}


@mcp.tool()
def listar_proximos_eventos(dias: int = 3, limite: int = 5) -> dict:
    """
    Lista os próximos eventos do Google Calendar para os próximos dias.
    Use quando o usuário perguntar 'o que tenho essa semana?', 'próximos eventos'
    ou 'minha agenda dos próximos dias'. Responda sempre em português.

    dias: quantos dias à frente verificar (padrão: 3)
    limite: número máximo de eventos a retornar (padrão: 5)
    """
    try:
        service = _get_gcal_service()
        tz = ZoneInfo(GCAL_TIMEZONE)
        agora = datetime.now(tz)
        fim   = agora + timedelta(days=dias)

        result = service.events().list(
            calendarId="primary",
            timeMin=agora.isoformat(),
            timeMax=fim.isoformat(),
            maxResults=limite,
            singleEvents=True,
            orderBy="startTime",
        ).execute()

        eventos = result.get("items", [])
        lista = []
        for e in eventos:
            inicio = e["start"].get("dateTime", e["start"].get("date", ""))
            if "T" in inicio:
                dt = datetime.fromisoformat(inicio)
                quando = dt.strftime("%d/%m às %H:%M")
            else:
                quando = inicio
            lista.append({"titulo": e.get("summary", "(sem título)"), "quando": quando})

        if not lista:
            return {"sucesso": True, "mensagem": f"Nenhum evento nos próximos {dias} dia(s)."}

        return {
            "sucesso": True,
            "mensagem": f"{len(lista)} evento(s) nos próximos {dias} dia(s).",
            "eventos": lista,
        }
    except Exception as e:
        logger.error(f"Erro Google Calendar: {e}")
        return {"sucesso": False, "mensagem": str(e)}


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logger.info("Cérebro por Voz iniciando — GitHub + Notion + Google Calendar")
    mcp.run(transport="stdio")
