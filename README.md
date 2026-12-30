# Cérebro por Voz

Você fala com um assistente de voz XiaoZhi e ele cria tarefas no GitHub, anota no Notion e marca compromissos no Google Calendar.

Material aberto e gratuito para consulta, estudo e download. É a minha forma de retribuir o que aprendi com a comunidade open source.

## O que faz

| Você fala | O que acontece |
| --- | --- |
| "Cria uma issue sobre o bug do login" | Cria a issue no GitHub |
| "Quais são as issues abertas?" | Lê as issues mais recentes |
| "Fecha a issue número 5" | Fecha a issue |
| "Anota no Notion: ideia de produto" | Cria uma página no seu database |
| "Procura no Notion sobre reunião" | Busca nas suas páginas |
| "Quais são minhas tarefas?" | Lista o database |
| "O que tenho hoje?" | Lê a agenda do dia |
| "Agenda reunião amanhã às 15h por 30 minutos" | Cria o evento |
| "O que tenho nos próximos dias?" | Lista os próximos eventos |

## Como funciona

```text
Sua voz --> XiaoZhi --> mcp_pipe.py --> brain.py --> GitHub, Notion e Google Calendar
```

O `brain.py` é um servidor MCP (Model Context Protocol) com 9 ferramentas. O `mcp_pipe.py` liga esse servidor ao XiaoZhi e reconecta sozinho se a conexão cair.

## O que você precisa

- Python 3.10 ou mais novo
- Um aparelho ou agente [XiaoZhi](https://github.com/78/xiaozhi-esp32) com o endereço MCP do painel dele
- Contas no GitHub, no Notion e no Google, só das integrações que quiser usar

## Como usar

1. Instale:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. Copie `.env.example` para `.env` e preencha.
3. No Notion, compartilhe o seu database com a integração que você criou.
4. Para a agenda, ative a Google Calendar API no [Google Cloud](https://console.cloud.google.com), crie uma credencial OAuth do tipo "App para computador", salve como `credentials.json` nesta pasta e rode:

   ```bash
   python3 autorizar_google.py
   ```

5. Ligue:

   ```bash
   python3 mcp_pipe.py brain.py
   ```

## Segurança

- O `.env`, o `credentials.json` e o `google_token.json` dão acesso às suas contas. O `.gitignore` já deixa os três de fora: mantenha assim.
- Use um token do GitHub só com permissão de Issues, e só no repositório que vai usar.
- O que você pede e o que as ferramentas respondem, como títulos de notas e compromissos, passa pelo serviço do XiaoZhi. Não use com dados sigilosos.

## Licença

MIT para o código próprio. Veja o arquivo [LICENSE](LICENSE) e os [créditos](CREDITOS.md) do trecho de outro projeto.

---

**Dostoiewsky Carvalho** | [DostoLab Tecnologia LTDA](https://dostolab.com.br)
