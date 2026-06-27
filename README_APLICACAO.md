# SmartFinance AI - Sala de Aula até API

Este pacote aplica a estrutura da sala de aula no diretório atual do projeto, mantendo a organização por apps:

- `users`
- `finance`
- `dashboard`
- `intelligence`
- `templates`
- `static/css`

## O que o script faz

- Cria/atualiza telas bonitas com sidebar, cards, gráficos e chat.
- Cria autenticação de usuário: login, logout e cadastro.
- Cria o modelo `Transaction`.
- Cria dashboard com métricas e gráficos Chart.js.
- Cria gestão financeira com lista e cadastro de transações.
- Cria APIs internas:
  - `/dashboard/api/insight/`
  - `/finance/api/summary/`
  - `/intelligence/api/chat/`
- Cria chat IA com Groq, mas com fallback local caso não tenha chave.
- Ajusta `settings.py`, `urls.py`, static files e templates.
- Gera migrations e aplica no banco.

## Como aplicar

Copie o arquivo abaixo para a raiz do projeto:

```text
Aplicar_SmartFinance_SalaAula_Ate_API.ps1
```

Depois execute:

```powershell
cd D:\Users\Leonardo\Documents\SmartFinance-SalaAula
.\.venv\Scripts\Activate.ps1

Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
Unblock-File .\Aplicar_SmartFinance_SalaAula_Ate_API.ps1
.\Aplicar_SmartFinance_SalaAula_Ate_API.ps1
```

Depois suba:

```powershell
python manage.py runserver
```

## Acessos

```text
http://127.0.0.1:8000/
http://127.0.0.1:8000/users/register/
http://127.0.0.1:8000/users/login/
http://127.0.0.1:8000/finance/
http://127.0.0.1:8000/intelligence/chat/
```

## Groq API

Sem chave Groq, o chat funciona com um interpretador local simples.

Para usar Groq:

1. Copie `.env.example` para `.env`.
2. Coloque sua chave:

```text
GROQ_API_KEY=sua_chave_aqui
```

3. Reinicie o servidor Django.
