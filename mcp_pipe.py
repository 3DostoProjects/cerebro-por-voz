"""
Simple MCP stdio <-> WebSocket pipe with optional unified config.
Version: 0.2.0
Autor original: projeto mcp-calculator, https://github.com/78/mcp-calculator (licença MIT)
Mensagens em português e pequenos ajustes: DostoLab. Veja CREDITOS.md.

Usage (env):
  export MCP_ENDPOINT=<ws_endpoint>

Run single server:
  python mcp_pipe.py brain.py
"""

import asyncio
import websockets
import subprocess
import logging
import os
import signal
import sys
import json
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('MCP_PIPE')

INITIAL_BACKOFF = 1
MAX_BACKOFF = 600


async def connect_with_retry(uri, target):
    reconnect_attempt = 0
    backoff = INITIAL_BACKOFF
    while True:
        try:
            if reconnect_attempt > 0:
                logger.info(f"[{target}] Aguardando {backoff}s antes de reconectar (tentativa {reconnect_attempt})...")
                await asyncio.sleep(backoff)
            await connect_to_server(uri, target)
        except Exception as e:
            reconnect_attempt += 1
            logger.warning(f"[{target}] Conexão encerrada (tentativa {reconnect_attempt}): {e}")
            backoff = min(backoff * 2, MAX_BACKOFF)


async def connect_to_server(uri, target):
    try:
        logger.info(f"[{target}] Conectando ao servidor WebSocket...")
        async with websockets.connect(uri) as websocket:
            logger.info(f"[{target}] Conectado com sucesso ao servidor WebSocket")

            cmd, env = build_server_command(target)
            process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                encoding='utf-8',
                text=True,
                env=env
            )
            logger.info(f"[{target}] Processo iniciado: {' '.join(cmd)}")

            await asyncio.gather(
                pipe_websocket_to_process(websocket, process, target),
                pipe_process_to_websocket(process, websocket, target),
                pipe_process_stderr_to_terminal(process, target)
            )
    except websockets.exceptions.ConnectionClosed as e:
        logger.error(f"[{target}] WebSocket fechado: {e}")
        raise
    except Exception as e:
        logger.error(f"[{target}] Erro de conexão: {e}")
        raise
    finally:
        if 'process' in locals():
            logger.info(f"[{target}] Encerrando processo")
            try:
                process.terminate()
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            logger.info(f"[{target}] Processo encerrado")


async def pipe_websocket_to_process(websocket, process, target):
    try:
        while True:
            message = await websocket.recv()
            logger.debug(f"[{target}] << {str(message)[:120]}")
            if isinstance(message, bytes):
                message = message.decode('utf-8')
            process.stdin.write(message + '\n')
            process.stdin.flush()
    except Exception as e:
        logger.error(f"[{target}] Erro WS→processo: {e}")
        raise
    finally:
        if not process.stdin.closed:
            process.stdin.close()


async def pipe_process_to_websocket(process, websocket, target):
    try:
        while True:
            data = await asyncio.to_thread(process.stdout.readline)
            if not data:
                logger.info(f"[{target}] Processo encerrou saída")
                break
            logger.debug(f"[{target}] >> {data[:120]}")
            await websocket.send(data)
    except Exception as e:
        logger.error(f"[{target}] Erro processo→WS: {e}")
        raise


async def pipe_process_stderr_to_terminal(process, target):
    try:
        while True:
            data = await asyncio.to_thread(process.stderr.readline)
            if not data:
                break
            sys.stderr.write(data)
            sys.stderr.flush()
    except Exception as e:
        logger.error(f"[{target}] Erro stderr: {e}")
        raise


def signal_handler(sig, frame):
    logger.info("Sinal de interrupção recebido, encerrando...")
    sys.exit(0)


def load_config():
    path = os.environ.get("MCP_CONFIG") or os.path.join(os.getcwd(), "mcp_config.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Falha ao carregar config {path}: {e}")
        return {}


def build_server_command(target=None):
    if target is None:
        assert len(sys.argv) >= 2, "Informe o nome do script ou servidor"
        target = sys.argv[1]

    cfg = load_config()
    servers = cfg.get("mcpServers", {}) if isinstance(cfg, dict) else {}

    if target in servers:
        entry = servers[target] or {}
        if entry.get("disabled"):
            raise RuntimeError(f"Servidor '{target}' está desabilitado")
        typ = (entry.get("type") or entry.get("transportType") or "stdio").lower()
        child_env = os.environ.copy()
        for k, v in (entry.get("env") or {}).items():
            child_env[str(k)] = str(v)
        if typ == "stdio":
            command = entry.get("command")
            args = entry.get("args") or []
            if not command:
                raise RuntimeError(f"Servidor '{target}' sem 'command'")
            return [command, *args], child_env
        if typ in ("sse", "http", "streamablehttp"):
            url = entry.get("url")
            if not url:
                raise RuntimeError(f"Servidor '{target}' sem 'url'")
            cmd = [sys.executable, "-m", "mcp_proxy"]
            if typ in ("http", "streamablehttp"):
                cmd += ["--transport", "streamablehttp"]
            headers = entry.get("headers") or {}
            for hk, hv in headers.items():
                cmd += ["-H", hk, str(hv)]
            cmd.append(url)
            return cmd, child_env
        raise RuntimeError(f"Tipo de servidor não suportado: {typ}")

    script_path = target
    if not os.path.exists(script_path):
        raise RuntimeError(f"'{target}' não é um servidor configurado nem um script existente")
    return [sys.executable, script_path], os.environ.copy()


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal_handler)

    endpoint_url = os.environ.get('MCP_ENDPOINT')
    if not endpoint_url:
        logger.error("Defina a variável de ambiente MCP_ENDPOINT")
        sys.exit(1)

    target_arg = sys.argv[1] if len(sys.argv) >= 2 else None

    async def _main():
        if not target_arg:
            cfg = load_config()
            servers_cfg = (cfg.get("mcpServers") or {})
            enabled = [n for n, e in servers_cfg.items() if not (e or {}).get("disabled")]
            if not enabled:
                raise RuntimeError("Nenhum servidor habilitado em mcp_config.json")
            logger.info(f"Iniciando servidores: {', '.join(enabled)}")
            tasks = [asyncio.create_task(connect_with_retry(endpoint_url, t)) for t in enabled]
            await asyncio.gather(*tasks)
        else:
            if os.path.exists(target_arg):
                await connect_with_retry(endpoint_url, target_arg)
            else:
                logger.error("Argumento deve ser um script Python local.")
                sys.exit(1)

    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        logger.info("Encerrado pelo usuário")
    except Exception as e:
        logger.error(f"Erro de execução: {e}")
