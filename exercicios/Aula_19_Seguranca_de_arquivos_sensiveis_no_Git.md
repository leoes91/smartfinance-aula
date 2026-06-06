# Aula 19 - Seguranca de arquivos sensiveis no Git

> Parte da documentação por aulas do projeto SmartFinance AI.

### Objetivo

Evitar que faturas, extratos, banco local e backups sejam enviados ao GitHub.

### Arquivos envolvidos

- `.gitignore`

### O que esta etapa entregou

- PDFs ignorados
- CSVs financeiros ignorados
- db.sqlite3 ignorado
- Backups locais ignorados

### Como validar

```powershell
git status
```

```powershell
git ls-files "*.pdf"
```

```powershell
git ls-files "db.sqlite3"
```

---
